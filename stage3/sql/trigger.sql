CREATE OR ALTER TRIGGER dbo.tr_InventoryAudit ON dbo.Inventory AFTER INSERT,UPDATE,DELETE AS
BEGIN
 SET NOCOUNT ON;
 INSERT dbo.StockAudit(ProductCode,BeforeQty,AfterQty,EventType,Actor,Reason)
 SELECT COALESCE(i.ProductCode,d.ProductCode),d.Quantity,i.Quantity,
 CASE WHEN d.ProductCode IS NULL THEN 'INSERT' WHEN i.ProductCode IS NULL THEN 'DELETE' ELSE 'UPDATE' END,
 COALESCE(CONVERT(nvarchar(128),SESSION_CONTEXT(N'actor')),ORIGINAL_LOGIN()),
 CONVERT(nvarchar(160),SESSION_CONTEXT(N'reason'))
 FROM inserted i FULL JOIN deleted d ON i.ProductCode=d.ProductCode
 WHERE d.ProductCode IS NULL OR i.ProductCode IS NULL OR i.Quantity<>d.Quantity;
END;
GO
-- 唯一扣库入口。每次状态语句可包含多张订单，按商品、订单排序取得库存。
CREATE OR ALTER TRIGGER dbo.tr_OrderComplete ON dbo.ShopOrder AFTER INSERT,UPDATE AS
BEGIN
 SET NOCOUNT ON;
 IF NOT UPDATE(Status) RETURN;
 IF EXISTS(SELECT 1 FROM inserted i JOIN deleted d ON d.OrderNo=i.OrderNo
  WHERE i.Status='DRAFT' AND d.Status IN ('COMPLETED','CANCELLED'))
  THROW 51307,N'已结束订单不能退回草稿',1;
 IF NOT EXISTS(SELECT 1 FROM inserted WHERE Status='COMPLETED') RETURN;
 IF EXISTS(SELECT 1 FROM inserted i LEFT JOIN deleted d ON i.OrderNo=d.OrderNo
  WHERE i.Status='COMPLETED' AND (d.Status IS NULL OR d.Status<>'DRAFT' OR i.StockApplied<>1 OR i.EmployeeCode IS NULL))
  THROW 51307,N'仅允许有经办员工的草稿完成一次',1;
 IF EXISTS(SELECT 1 FROM inserted i OUTER APPLY
  (SELECT SUM(l.Quantity*l.UnitPrice) Amt,COUNT(*) N FROM dbo.OrderLine l WHERE l.OrderNo=i.OrderNo)x
  WHERE i.Status='COMPLETED' AND (x.N=0 OR i.PaidAmount IS NULL OR x.Amt<>i.PaidAmount OR x.Amt<=0))
  THROW 51308,N'订单为空或成交合计不符',1;
 IF EXISTS(SELECT 1 FROM inserted i JOIN dbo.OrderLine l ON l.OrderNo=i.OrderNo
  JOIN dbo.Product p ON p.ProductCode=l.ProductCode CROSS APPLY
  (SELECT SUM(z.ListPrice*z.Quantity) Gross FROM dbo.OrderLine z WHERE z.OrderNo=i.OrderNo) g
  WHERE i.Status='COMPLETED' AND
  (p.IsActive=0 OR l.Quantity<=0 OR l.ListPrice IS NULL OR l.DiscountRate IS NULL OR
   l.DiscountRate<>dbo.fn_DiscountRate(CASE WHEN i.MemberCode IS NULL THEN 0 ELSE 1 END,g.Gross) OR
   l.UnitPrice<>dbo.fn_DealPrice(l.ListPrice,l.DiscountRate))) THROW 51309,N'商品或成交价无效',1;
 DECLARE @Code varchar(12),@Qty bigint,@Order varchar(24),@Employee varchar(12);
 DECLARE demand CURSOR LOCAL FAST_FORWARD FOR
 SELECT l.ProductCode,SUM(CONVERT(bigint,l.Quantity)),i.OrderNo,i.EmployeeCode
 FROM inserted i JOIN dbo.OrderLine l ON l.OrderNo=i.OrderNo WHERE i.Status='COMPLETED'
 GROUP BY l.ProductCode,i.OrderNo,i.EmployeeCode ORDER BY l.ProductCode,i.OrderNo;
 OPEN demand; FETCH NEXT FROM demand INTO @Code,@Qty,@Order,@Employee;
 BEGIN TRY
  WHILE @@FETCH_STATUS=0 BEGIN
   EXEC sys.sp_set_session_context N'actor',@Employee; EXEC sys.sp_set_session_context N'reason',@Order;
   UPDATE dbo.Inventory WITH(ROWLOCK) SET Quantity=Quantity-@Qty,UpdatedAt=SYSUTCDATETIME()
    WHERE ProductCode=@Code AND Quantity>=@Qty;
   IF @@ROWCOUNT<>1 THROW 51306,N'可售库存不足',1;
   FETCH NEXT FROM demand INTO @Code,@Qty,@Order,@Employee;
  END;
  CLOSE demand; DEALLOCATE demand;
  EXEC sys.sp_set_session_context N'actor',NULL; EXEC sys.sp_set_session_context N'reason',NULL;
 END TRY BEGIN CATCH
  EXEC sys.sp_set_session_context N'actor',NULL; EXEC sys.sp_set_session_context N'reason',NULL;
  THROW;
 END CATCH;
END;

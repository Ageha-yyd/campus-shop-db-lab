-- 人工录单与确认入库独立。可先保存一张含多种商品的待入库单。
CREATE OR ALTER PROCEDURE dbo.usp_CreateReceipt @No varchar(24),@Employee varchar(12),@Lines nvarchar(max) AS
BEGIN
 SET NOCOUNT ON; SET XACT_ABORT ON;
 BEGIN TRY
  BEGIN TRAN;
  IF NULLIF(TRIM(@No),'') IS NULL OR ISNULL(ISJSON(@Lines,ARRAY),0)=0 THROW 51310,N'补货编号或明细无效',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Employee WHERE EmployeeCode=@Employee AND IsActive=1) THROW 51304,N'经办员工无效',1;
  DECLARE @Items TABLE(Code nvarchar(4000),Qty int);
  INSERT @Items SELECT JSON_VALUE(value,'$.product_code'),TRY_CONVERT(int,JSON_VALUE(value,'$.quantity')) FROM OPENJSON(@Lines);
  IF NOT EXISTS(SELECT 1 FROM @Items) OR EXISTS(SELECT 1 FROM @Items l LEFT JOIN dbo.Product p ON p.ProductCode=l.Code
   WHERE p.ProductCode IS NULL OR p.IsActive=0 OR l.Qty IS NULL OR l.Qty<=0)
   OR EXISTS(SELECT Code FROM @Items GROUP BY Code HAVING COUNT(*)>1) THROW 51310,N'需要有效商品、正整数数量且每种商品仅一行',1;
  IF EXISTS(SELECT 1 FROM dbo.Restock WITH(UPDLOCK,HOLDLOCK) WHERE ReceiptNo=@No) THROW 51311,N'补货单号已使用',1;
  INSERT dbo.Restock(ReceiptNo,EmployeeCode) VALUES(@No,@Employee);
  INSERT dbo.RestockLine(ReceiptNo,ProductCode,Quantity) SELECT @No,Code,Qty FROM @Items;
  COMMIT;
 END TRY BEGIN CATCH IF XACT_STATE()<>0 ROLLBACK; THROW; END CATCH;
END;
GO
CREATE OR ALTER PROCEDURE dbo.usp_Receive @No varchar(24),@Employee varchar(12) AS
BEGIN
 SET NOCOUNT ON; SET XACT_ABORT ON;
 BEGIN TRY
  BEGIN TRAN;
  DECLARE @State varchar(8),@Code varchar(12),@Qty int;
  SELECT @State=Status FROM dbo.Restock WITH(UPDLOCK,HOLDLOCK) WHERE ReceiptNo=@No;
  IF @State IS NULL OR @State<>'PENDING' THROW 51311,N'补货单不存在或已经入库',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Employee WHERE EmployeeCode=@Employee AND IsActive=1) THROW 51304,N'员工无效',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.RestockLine WITH(HOLDLOCK) WHERE ReceiptNo=@No) THROW 51310,N'补货单无明细',1;
  DECLARE incoming CURSOR LOCAL FAST_FORWARD FOR SELECT ProductCode,Quantity FROM dbo.RestockLine WITH(HOLDLOCK)
   WHERE ReceiptNo=@No ORDER BY ProductCode;
  OPEN incoming; FETCH NEXT FROM incoming INTO @Code,@Qty;
  EXEC sys.sp_set_session_context N'actor',@Employee; EXEC sys.sp_set_session_context N'reason',@No;
  WHILE @@FETCH_STATUS=0 BEGIN
   IF NOT EXISTS(SELECT 1 FROM dbo.Product WHERE ProductCode=@Code AND IsActive=1) THROW 51309,N'入库商品无效或已下架',1;
   IF EXISTS(SELECT 1 FROM dbo.Inventory WITH(ROWLOCK,UPDLOCK,HOLDLOCK) WHERE ProductCode=@Code)
    UPDATE dbo.Inventory SET Quantity=Quantity+@Qty,UpdatedAt=SYSUTCDATETIME() WHERE ProductCode=@Code;
   ELSE INSERT dbo.Inventory(ProductCode,Quantity) VALUES(@Code,@Qty);
   FETCH NEXT FROM incoming INTO @Code,@Qty;
  END;
  CLOSE incoming; DEALLOCATE incoming;
  UPDATE dbo.Restock SET Status='RECEIVED',ReceivedAt=SYSUTCDATETIME(),EmployeeCode=@Employee WHERE ReceiptNo=@No;
  EXEC sys.sp_set_session_context N'actor',NULL; EXEC sys.sp_set_session_context N'reason',NULL;
  COMMIT;
 END TRY BEGIN CATCH
  IF XACT_STATE()<>0 ROLLBACK;
  EXEC sys.sp_set_session_context N'actor',NULL; EXEC sys.sp_set_session_context N'reason',NULL;
  THROW;
 END CATCH;
END;

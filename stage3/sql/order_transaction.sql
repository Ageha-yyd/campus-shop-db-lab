CREATE OR ALTER PROCEDURE dbo.usp_CompleteOrder @OrderNo varchar(24),@Employee varchar(12) AS
BEGIN
 SET NOCOUNT ON; SET XACT_ABORT ON;
 BEGIN TRY
  BEGIN TRAN;
  DECLARE @State varchar(12),@Member bit,@Gross decimal(18,2),@Rate decimal(5,4),@Paid decimal(18,2);
  SELECT @State=Status,@Member=CASE WHEN MemberCode IS NULL THEN 0 ELSE 1 END
   FROM dbo.ShopOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderNo=@OrderNo;
  IF @State IS NULL THROW 51104,N'订单不存在',1;
  IF @State<>'DRAFT' THROW 51307,N'仅草稿可以完成一次',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Employee WHERE EmployeeCode=@Employee AND IsActive=1) THROW 51304,N'员工无效',1;
  SELECT @Gross=SUM(Quantity*UnitPrice) FROM dbo.OrderLine WITH(UPDLOCK,HOLDLOCK) WHERE OrderNo=@OrderNo;
  IF @Gross IS NULL OR @Gross<=0 THROW 51308,N'订单为空或金额无效',1;
  SET @Rate=dbo.fn_DiscountRate(@Member,@Gross);
  UPDATE dbo.OrderLine SET ListPrice=UnitPrice,DiscountRate=@Rate,UnitPrice=dbo.fn_DealPrice(UnitPrice,@Rate)
   WHERE OrderNo=@OrderNo;
  SELECT @Paid=SUM(Quantity*UnitPrice) FROM dbo.OrderLine WHERE OrderNo=@OrderNo;
  UPDATE dbo.ShopOrder SET Status='COMPLETED',EmployeeCode=@Employee,StockApplied=1,PaidAmount=@Paid WHERE OrderNo=@OrderNo;
  -- UPDATE 触发 tr_OrderComplete，逐商品执行条件扣减；拒绝会撤回明细定价和全部库存变化。
  COMMIT;
 END TRY BEGIN CATCH
  IF XACT_STATE()<>0 ROLLBACK;
  THROW;
 END CATCH;
END;

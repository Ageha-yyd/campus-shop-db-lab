CREATE OR ALTER PROCEDURE dbo.usp_SalesStats @Start date,@End date AS
BEGIN
 SET NOCOUNT ON;
 IF @Start IS NULL OR @End IS NULL OR @Start>@End THROW 51302,N'统计日期缺失或起止颠倒',1;
 SELECT (SELECT COUNT(*) FROM dbo.ShopOrder WHERE Status='COMPLETED' AND CONVERT(date,OrderedAt) BETWEEN @Start AND @End) OrderCount,
 COALESCE(SUM(UnitsSold),0) UnitsSold,COALESCE(SUM(SalesAmount),0) SalesAmount FROM dbo.fn_SalesSummary(@Start,@End);
 SELECT * FROM dbo.fn_SalesSummary(@Start,@End) ORDER BY ProductCode;
END;
GO
CREATE OR ALTER PROCEDURE dbo.usp_AdjustStock @Product varchar(12),@Delta int,@Reason nvarchar(160),@Employee varchar(12) AS
BEGIN
 SET NOCOUNT ON; SET XACT_ABORT ON;
 BEGIN TRY
  BEGIN TRAN;
  IF @Delta IS NULL OR @Delta=0 OR NULLIF(TRIM(@Reason),'') IS NULL THROW 51303,N'调整量必须非零，原因必填',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Employee WHERE EmployeeCode=@Employee AND IsActive=1) THROW 51304,N'员工不存在或已停用',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Product WITH(UPDLOCK,HOLDLOCK) WHERE ProductCode=@Product) THROW 51305,N'商品不存在',1;
  EXEC sys.sp_set_session_context N'actor',@Employee;
  EXEC sys.sp_set_session_context N'reason',@Reason;
  IF NOT EXISTS(SELECT 1 FROM dbo.Inventory WITH(UPDLOCK,HOLDLOCK) WHERE ProductCode=@Product)
  BEGIN
   IF @Delta<0 THROW 51306,N'库存不足',1;
   INSERT dbo.Inventory(ProductCode,Quantity) VALUES(@Product,@Delta);
  END
  ELSE BEGIN
   UPDATE dbo.Inventory SET Quantity=Quantity+@Delta,UpdatedAt=SYSUTCDATETIME()
    WHERE ProductCode=@Product AND CONVERT(bigint,Quantity)+@Delta BETWEEN 0 AND 2147483647;
   IF @@ROWCOUNT<>1 THROW 51306,N'库存不足或超过上限',1;
  END;
  EXEC sys.sp_set_session_context N'actor',NULL; EXEC sys.sp_set_session_context N'reason',NULL;
  SELECT ProductCode,Quantity FROM dbo.Inventory WHERE ProductCode=@Product;
  COMMIT;
 END TRY BEGIN CATCH
  IF XACT_STATE()<>0 ROLLBACK;
  EXEC sys.sp_set_session_context N'actor',NULL; EXEC sys.sp_set_session_context N'reason',NULL;
  THROW;
 END CATCH;
END;
GO
CREATE OR ALTER PROCEDURE dbo.usp_CountStock @Product varchar(12),@Count int,@Employee varchar(12) AS
BEGIN
 SET NOCOUNT ON; SET XACT_ABORT ON;
 BEGIN TRY
  BEGIN TRAN;
  IF @Count IS NULL OR @Count<0 THROW 51303,N'盘点数量不能为负',1;
  IF NOT EXISTS(SELECT 1 FROM dbo.Product WITH(UPDLOCK,HOLDLOCK) WHERE ProductCode=@Product) THROW 51305,N'商品不存在',1;
  DECLARE @Old int=(SELECT Quantity FROM dbo.Inventory WITH(UPDLOCK,HOLDLOCK) WHERE ProductCode=@Product);
  DECLARE @Delta int=@Count-COALESCE(@Old,0);
  IF @Delta<>0 EXEC dbo.usp_AdjustStock @Product,@Delta,N'门店盘点',@Employee;
  ELSE IF @Old IS NULL BEGIN
   EXEC sys.sp_set_session_context N'actor',@Employee;
   INSERT dbo.Inventory(ProductCode,Quantity) VALUES(@Product,0);
   EXEC sys.sp_set_session_context N'actor',NULL;
  END;
  COMMIT;
 END TRY BEGIN CATCH
  IF XACT_STATE()<>0 ROLLBACK;
  EXEC sys.sp_set_session_context N'actor',NULL;
  THROW;
 END CATCH;
END;

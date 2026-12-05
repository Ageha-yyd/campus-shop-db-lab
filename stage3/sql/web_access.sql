CREATE OR ALTER PROCEDURE dbo.usp_OrderAction @ActorId int,@OrderNo varchar(24),@Action varchar(12)
AS
BEGIN
 SET NOCOUNT ON; SET XACT_ABORT ON;
 IF @@TRANCOUNT=0 THROW 51109,'Transaction required.',1;
 DECLARE @Role varchar(12),@Employee varchar(12),@Owner int,@Status varchar(12),@Applied bit;
 SELECT @Role=Role,@Employee=EmployeeCode FROM dbo.AppUser WHERE UserId=@ActorId AND IsActive=1;
 IF @Role IS NULL OR ((USER_NAME()='mt_customer' OR IS_ROLEMEMBER('web_customer')=1) AND @Role<>'customer') THROW 51103,'Actor not allowed.',1;
 SELECT @Owner=CreatedByUserId,@Status=Status,@Applied=StockApplied FROM dbo.ShopOrder WITH(UPDLOCK,HOLDLOCK) WHERE OrderNo=@OrderNo;
 IF @Status IS NULL OR (@Role='customer' AND (@Owner IS NULL OR @Owner<>@ActorId)) THROW 51104,'Order not accessible.',1;
 IF @Action='delete'
 BEGIN
  IF @Status<>'DRAFT' THROW 51106,'Only drafts can be deleted.',1;
  DELETE dbo.OrderLine WHERE OrderNo=@OrderNo; DELETE dbo.ShopOrder WHERE OrderNo=@OrderNo; RETURN;
 END;
 IF @Action='submit'
 BEGIN
  IF @Role='customer' THROW 51103,N'需要店员确认',1;
  EXEC dbo.usp_CompleteOrder @OrderNo,@Employee;
 END
 ELSE IF @Action='cancel'
 BEGIN
  IF @Status='CANCELLED' THROW 51106,'Already cancelled.',1;
  IF @Status='COMPLETED' AND (@Role='customer' OR @Applied=0) THROW 51103,'Cancellation not allowed.',1;
  IF @Applied=1
  BEGIN
   EXEC sys.sp_set_session_context N'actor',@Employee; EXEC sys.sp_set_session_context N'reason',@OrderNo;
   -- Inventory is optional: an administrator may delete a sold-out zero row.
   -- A cancellation must recreate that row, rather than silently losing the return.
   DECLARE @ReturnProduct varchar(12),@ReturnQty int,@ExistingStock int;
   DECLARE returns CURSOR LOCAL FAST_FORWARD FOR
    SELECT ProductCode,SUM(Quantity) FROM dbo.OrderLine WHERE OrderNo=@OrderNo GROUP BY ProductCode ORDER BY ProductCode;
   OPEN returns; FETCH NEXT FROM returns INTO @ReturnProduct,@ReturnQty;
   WHILE @@FETCH_STATUS=0
   BEGIN
    SELECT @ReturnProduct=ProductCode FROM dbo.Product WITH(UPDLOCK,HOLDLOCK) WHERE ProductCode=@ReturnProduct;
    SET @ExistingStock=NULL;
    SELECT @ExistingStock=Quantity FROM dbo.Inventory WITH(UPDLOCK,HOLDLOCK) WHERE ProductCode=@ReturnProduct;
    IF @ExistingStock IS NULL
     INSERT dbo.Inventory(ProductCode,Quantity) VALUES(@ReturnProduct,@ReturnQty);
    ELSE
     UPDATE dbo.Inventory SET Quantity=Quantity+@ReturnQty,UpdatedAt=SYSUTCDATETIME() WHERE ProductCode=@ReturnProduct;
    FETCH NEXT FROM returns INTO @ReturnProduct,@ReturnQty;
   END;
   CLOSE returns; DEALLOCATE returns;
  END;
  EXEC sys.sp_set_session_context N'actor',NULL; EXEC sys.sp_set_session_context N'reason',NULL;
  UPDATE dbo.ShopOrder SET Status='CANCELLED',StockApplied=0 WHERE OrderNo=@OrderNo;
 END
 ELSE THROW 51101,'Unknown action.',1;
END;
GO

GRANT EXECUTE ON dbo.usp_SalesStats TO mt_admin,mt_clerk;
GRANT EXECUTE ON dbo.fn_RestockQty TO mt_admin,mt_clerk,mt_customer;
GRANT EXECUTE ON dbo.usp_CountStock TO mt_admin;
GRANT EXECUTE ON dbo.usp_CreateReceipt TO mt_admin;
GRANT EXECUTE ON dbo.usp_Receive TO mt_admin;
GRANT SELECT ON dbo.Restock TO mt_admin;
GRANT SELECT ON dbo.RestockLine TO mt_admin;
GO

CREATE OR ALTER PROCEDURE dbo.usp_OrderLines @ActorId int,@OrderNo varchar(24)
AS
BEGIN
 SET NOCOUNT ON;
 DECLARE @Role varchar(12)=(SELECT Role FROM dbo.AppUser WHERE UserId=@ActorId AND IsActive=1);
 IF @Role IS NULL OR ((USER_NAME()='mt_customer' OR IS_ROLEMEMBER('web_customer')=1) AND @Role<>'customer') THROW 51103,'Actor not allowed.',1;
 IF NOT EXISTS(SELECT 1 FROM dbo.ShopOrder WHERE OrderNo=@OrderNo AND (@Role<>'customer' OR CreatedByUserId=@ActorId))
  THROW 51104,'Order not accessible.',1;
 SELECT l.LineNumber,l.ProductCode,p.ProductName,l.Quantity,l.ListPrice,l.DiscountRate,l.UnitPrice,l.Quantity*l.UnitPrice AS Amount,
  (l.ListPrice-l.UnitPrice)*l.Quantity AS SavedAmount
 FROM dbo.OrderLine l JOIN dbo.Product p ON p.ProductCode=l.ProductCode WHERE l.OrderNo=@OrderNo ORDER BY l.LineNumber;
END;
GO

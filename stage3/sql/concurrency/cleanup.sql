-- 各 A/B 查询窗口先执行第一批，再由一个窗口单独执行第二批。
IF @@TRANCOUNT>0 ROLLBACK;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SET DEADLOCK_PRIORITY NORMAL;
SET LOCK_TIMEOUT -1;
SELECT @@SPID SPID,@@TRANCOUNT OpenTransactions;
GO
IF DB_NAME() NOT LIKE 'MilkTeaShopV20%[_]Test' OR OBJECT_ID('dbo.StockAudit') IS NULL
 THROW 51350,N'仅允许专用测试副本',1;
BEGIN TRAN;
DELETE FROM dbo.OrderLine WHERE OrderNo LIKE 'S3-%';
DELETE FROM dbo.ShopOrder WHERE OrderNo LIKE 'S3-%';
DELETE FROM dbo.RestockLine WHERE ReceiptNo LIKE 'S3-%';
DELETE FROM dbo.Restock WHERE ReceiptNo LIKE 'S3-%';
UPDATE i SET Quantity=b.Quantity,UpdatedAt=b.UpdatedAt FROM dbo.Inventory i
 JOIN dbo.Baseline_Inventory b ON b.ProductCode=i.ProductCode WHERE i.ProductCode IN ('D001','D002');
DELETE FROM dbo.StockAudit WHERE ProductCode IN ('D001','D002') OR ProductCode LIKE 'S3-%';
COMMIT;

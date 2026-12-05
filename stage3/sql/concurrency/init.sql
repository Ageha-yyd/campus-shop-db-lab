-- 仅在专用测试副本执行。先关闭上轮会话；此脚本可重复运行。
IF DB_NAME() NOT LIKE 'MilkTeaShopV20%[_]Test' OR OBJECT_ID('dbo.StockAudit') IS NULL
 THROW 51350,N'请连接 v2.0 的专用 _Test 副本',1;
SET NOCOUNT ON; SET XACT_ABORT ON;
BEGIN TRAN;
DELETE FROM dbo.OrderLine WHERE OrderNo LIKE 'S3-%';
DELETE FROM dbo.ShopOrder WHERE OrderNo LIKE 'S3-%';
DELETE FROM dbo.RestockLine WHERE ReceiptNo LIKE 'S3-%';
DELETE FROM dbo.Restock WHERE ReceiptNo LIKE 'S3-%';
UPDATE dbo.Inventory SET Quantity=CASE ProductCode WHEN 'D001' THEN 10 ELSE 8 END
 WHERE ProductCode IN ('D001','D002');
DELETE FROM dbo.StockAudit WHERE ProductCode IN ('D001','D002') OR ProductCode LIKE 'S3-%';
INSERT dbo.ShopOrder(OrderNo,Status,OrderedAt) VALUES
 ('S3-ORDER','DRAFT','20261201'),('S3-Q','DRAFT','20261201'),('S3-SIX-A','DRAFT','20261201'),('S3-SIX-B','DRAFT','20261201');
INSERT dbo.OrderLine(OrderNo,LineNumber,ProductCode,Quantity,UnitPrice) VALUES
 ('S3-ORDER',1,'D001',2,6),('S3-Q',1,'D002',1,7),('S3-SIX-A',1,'D001',6,6),('S3-SIX-B',1,'D001',6,6);
EXEC dbo.usp_CreateReceipt 'S3-P','E003',N'[{"product_code":"D001","quantity":5}]';
EXEC dbo.usp_CreateReceipt 'S3-RQ','E003',N'[{"product_code":"D002","quantity":3}]';
COMMIT;
SELECT @@SPID SPID,DB_NAME() DBName,SERVERPROPERTY('ProductVersion') ProductVersion,
 is_read_committed_snapshot_on RCSI FROM sys.databases WHERE name=DB_NAME();
SELECT ProductCode,Quantity FROM dbo.Inventory WHERE ProductCode IN ('D001','D002') ORDER BY ProductCode;

-- SSMS 实验。先在专用 _Test 库执行 concurrency/init.sql；下列批次逐项运行。
IF DB_NAME() NOT LIKE 'MilkTeaShopV20%[_]Test' THROW 51350,N'需要专用测试副本',1;
EXEC dbo.usp_SalesStats '20261001','20261004';
SELECT * FROM dbo.fn_SalesSummary('20261001','20261004') WHERE UnitsSold>=4;
SELECT dbo.fn_RestockQty('D001',NULL) RestockCups,dbo.fn_DiscountRate(1,12) MemberRate,
 dbo.fn_DealPrice(6,dbo.fn_DiscountRate(1,12)) DealPrice;
BEGIN TRY EXEC dbo.usp_SalesStats '20261004','20261001'; END TRY
BEGIN CATCH SELECT ERROR_NUMBER() ErrorCode,ERROR_MESSAGE() Message; END CATCH;
BEGIN TRY EXEC dbo.usp_AdjustStock 'D001',0,N'门店复盘','E003'; END TRY
BEGIN CATCH SELECT ERROR_NUMBER() ErrorCode,ERROR_MESSAGE() Message; END CATCH;
BEGIN TRAN;
EXEC dbo.usp_AdjustStock 'D001',2,N'门店复盘','E003';
SELECT * FROM dbo.StockAudit WHERE ProductCode='D001' ORDER BY AuditId;
ROLLBACK;
EXEC dbo.usp_CategoryTree 1;
EXEC dbo.usp_CategoryTree 2;
EXEC dbo.usp_CategoryTree 4;
EXEC dbo.usp_CategoryTree 99;
-- 完整逐项正反例与前后快照见 tools/verify.py。清理时执行 concurrency/cleanup.sql。

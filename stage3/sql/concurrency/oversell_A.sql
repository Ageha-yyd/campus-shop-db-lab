-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2。
-- 遇等待时切回另一窗口，不整文件执行。两单各买 6 杯，B1 等待 A2 后因缺货失败，剩 4 杯。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP A1
BEGIN TRAN;
EXEC dbo.usp_CompleteOrder 'S3-SIX-A','E001';
GO
-- STEP A2
COMMIT;
GO

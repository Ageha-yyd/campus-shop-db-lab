-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2。
-- 遇等待时切回另一窗口，不整文件执行。B1 首先请求 P 并等待；A2 提交后 B 按 P、Q 入库。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP B1
BEGIN TRAN;
EXEC dbo.usp_Receive 'S3-P','E003';
EXEC dbo.usp_Receive 'S3-RQ','E003';
COMMIT;
GO

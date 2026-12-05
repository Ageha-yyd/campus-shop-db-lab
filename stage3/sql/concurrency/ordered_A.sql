-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2。
-- 遇等待时切回另一窗口，不整文件执行。B1 首先请求 P 并等待；A2 提交后 B 按 P、Q 入库。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP A1
BEGIN TRAN;
EXEC dbo.usp_CompleteOrder 'S3-ORDER','E001';
GO
-- STEP A2
EXEC dbo.usp_CompleteOrder 'S3-Q','E001';
COMMIT;
GO

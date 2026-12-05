-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2 → B2。
-- 遇等待时切回另一窗口，不整文件执行。B1 读到 15，A2 回滚后 B2 读到 10。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP A1
BEGIN TRAN;
EXEC dbo.usp_Receive 'S3-P','E003';
GO
-- STEP A2
ROLLBACK;
GO

-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2 → B2。
-- 遇等待时切回另一窗口，不整文件执行。A2 等待后执行 B2；B 为低优先级牺牲者，整笔回滚。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP B1
SET DEADLOCK_PRIORITY LOW;
BEGIN TRAN;
EXEC dbo.usp_Receive 'S3-RQ','E003';
GO
-- STEP B2
EXEC dbo.usp_Receive 'S3-P','E003';
COMMIT;
GO

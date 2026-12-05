-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2。
-- 遇等待时切回另一窗口，不整文件执行。B1 等待，A2 仍读 10 并提交，再放行 B。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP A1
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRAN;
SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001';
GO
-- STEP A2
SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001';
COMMIT;
GO

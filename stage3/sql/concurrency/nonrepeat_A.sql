-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2。
-- 遇等待时切回另一窗口，不整文件执行。A1 读 10，B1 提交，A2 再读 15。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP A1
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRAN;
SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001';
GO
-- STEP A2
SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001';
COMMIT;
GO

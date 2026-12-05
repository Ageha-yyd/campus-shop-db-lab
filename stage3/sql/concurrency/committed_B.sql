-- 先单独执行 init.sql，再以两个独立连接执行 A1 → B1 → A2。
-- 遇等待时切回另一窗口，不整文件执行。RCSI 关闭时 B1 等待 A2；开启时读已提交版本 10。
-- 新连接先执行本批以登记会话。每轮结束依 cleanup.sql 清理。
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT @@SPID SPID;
GO
-- STEP B1
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001';
GO

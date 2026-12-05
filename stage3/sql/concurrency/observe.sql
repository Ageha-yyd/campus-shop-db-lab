-- 在阻塞者空闲窗口或另开观察窗口执行。填写 A、B 的实际 SPID。
DECLARE @A int=0,@B int=0;
SELECT session_id,blocking_session_id,wait_type,wait_resource FROM sys.dm_exec_requests
 WHERE session_id IN (@A,@B);
SELECT l.request_session_id SessionId,l.resource_type Resource,l.request_mode Mode,l.request_status Status,
 l.resource_description KeyResource,OBJECT_NAME(p.object_id) TableName FROM sys.dm_tran_locks l
 LEFT JOIN sys.partitions p ON p.hobt_id=l.resource_associated_entity_id
 WHERE l.resource_database_id=DB_ID() AND l.request_session_id IN (@A,@B)
 ORDER BY SessionId,Resource;
SELECT ProductCode,CONVERT(varchar(64),%%lockres%%) KeyResource FROM dbo.Inventory WITH(READUNCOMMITTED)
 WHERE ProductCode IN ('D001','D002');

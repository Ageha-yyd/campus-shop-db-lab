-- 在独立的 v1.0 副本上，由安装器在同一事务中执行升级。
IF NOT EXISTS(SELECT 1 FROM dbo.SchemaVersion WHERE Version='1.0')
 OR EXISTS(SELECT 1 FROM dbo.SchemaVersion WHERE Version='2.0')
 THROW 51301,N'需要尚未升级的 v1.0 副本',1;
ALTER TABLE dbo.OrderLine ADD ListPrice decimal(10,2) NULL,
 DiscountRate decimal(5,4) NULL CHECK (DiscountRate BETWEEN 0 AND 1);
ALTER TABLE dbo.ShopOrder ADD PaidAmount decimal(18,2) NULL CHECK(PaidAmount>=0);
CREATE TABLE dbo.StockAudit(
 AuditId bigint IDENTITY PRIMARY KEY, ProductCode varchar(12) NOT NULL,
 BeforeQty int NULL, AfterQty int NULL, Delta AS (ISNULL(AfterQty,0)-ISNULL(BeforeQty,0)),
 EventType varchar(8) NOT NULL, Actor nvarchar(128) NOT NULL, Reason nvarchar(160) NULL,
 RecordedAt datetime2(3) NOT NULL DEFAULT SYSUTCDATETIME()
);
CREATE TABLE dbo.Restock(
 ReceiptNo varchar(24) PRIMARY KEY, EmployeeCode varchar(12) NOT NULL REFERENCES dbo.Employee,
 Status varchar(8) NOT NULL DEFAULT 'PENDING', ReceivedAt datetime2(3) NULL,
 CHECK ((Status='PENDING' AND ReceivedAt IS NULL) OR (Status='RECEIVED' AND ReceivedAt IS NOT NULL))
);
CREATE TABLE dbo.RestockLine(
 ReceiptNo varchar(24) NOT NULL REFERENCES dbo.Restock, ProductCode varchar(12) NOT NULL REFERENCES dbo.Product,
 Quantity int NOT NULL CHECK(Quantity>0), PRIMARY KEY(ReceiptNo,ProductCode)
);
CREATE TABLE dbo.DrinkCategory(CategoryId int PRIMARY KEY, ParentId int NULL REFERENCES dbo.DrinkCategory,
 Name nvarchar(30) NOT NULL UNIQUE, CHECK(ParentId<>CategoryId));
INSERT dbo.DrinkCategory VALUES(1,NULL,N'饮品'),(2,1,N'调制饮品'),(3,1,N'清饮'),(4,2,N'奶茶'),
 (5,2,N'果茶'),(6,3,N'纯茶'),(7,3,N'柠檬饮品');
GO
UPDATE o SET PaidAmount=x.Amount FROM dbo.ShopOrder o CROSS APPLY
 (SELECT SUM(l.UnitPrice*l.Quantity) Amount FROM dbo.OrderLine l WHERE l.OrderNo=o.OrderNo)x WHERE o.Status='COMPLETED';

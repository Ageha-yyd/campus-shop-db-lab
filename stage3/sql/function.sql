-- 补足到两倍阈值。默认只在达到预警线时建议补货；显式目标则直接算缺口。
CREATE OR ALTER FUNCTION dbo.fn_RestockQty(@Product varchar(12),@Target int)
RETURNS bigint AS
BEGIN
 DECLARE @Stock int,@Threshold int,@Goal bigint;
 SELECT @Stock=COALESCE(i.Quantity,0),@Threshold=p.RestockThreshold FROM dbo.Product p
 LEFT JOIN dbo.Inventory i ON i.ProductCode=p.ProductCode WHERE p.ProductCode=@Product;
 IF @Threshold IS NULL OR @Target<0 RETURN NULL;
 IF @Target IS NULL AND @Stock>@Threshold RETURN 0;
 SET @Goal=COALESCE(CONVERT(bigint,@Target),2*CONVERT(bigint,@Threshold));
 RETURN CASE WHEN @Stock<@Goal THEN @Goal-@Stock ELSE 0 END;
END;
GO
-- 返回减免比例；满50元减10%，其余会员减5%，不叠加。
CREATE OR ALTER FUNCTION dbo.fn_DiscountRate(@Member bit,@Gross decimal(18,2))
RETURNS decimal(5,4) AS
BEGIN
 RETURN CASE WHEN @Member IS NULL OR @Gross IS NULL OR @Gross<0 THEN NULL
 WHEN @Gross>=50 THEN 0.10 WHEN @Member=1 THEN 0.05 ELSE 0 END;
END;
GO
CREATE OR ALTER FUNCTION dbo.fn_DealPrice(@List decimal(10,2),@Rate decimal(5,4))
RETURNS decimal(10,2) AS
BEGIN
 RETURN CASE WHEN @List>=0 AND @Rate BETWEEN 0 AND 1 THEN ROUND(@List*(1-@Rate),2) END;
END;
GO
CREATE OR ALTER FUNCTION dbo.fn_SalesSummary(@Start date,@End date)
RETURNS TABLE AS RETURN (
 SELECT p.ProductCode,p.ProductName,SUM(CONVERT(bigint,l.Quantity)) UnitsSold,
 SUM(l.Quantity*l.UnitPrice) SalesAmount,COUNT(DISTINCT o.OrderNo) OrderCount
 FROM dbo.ShopOrder o JOIN dbo.OrderLine l ON o.OrderNo=l.OrderNo
 JOIN dbo.Product p ON p.ProductCode=l.ProductCode
 WHERE o.Status='COMPLETED' AND CONVERT(date,o.OrderedAt) BETWEEN @Start AND @End
 GROUP BY p.ProductCode,p.ProductName
);

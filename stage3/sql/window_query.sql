-- 业务日期均为 UTC。并列销量共享名次，以编号稳定展示。
WITH Sales AS (SELECT * FROM dbo.fn_SalesSummary('00010101','99991231'))
SELECT ProductCode,ProductName,UnitsSold,DENSE_RANK() OVER(ORDER BY UnitsSold DESC) SalesRank
FROM Sales ORDER BY SalesRank,ProductCode;
GO
-- 同日的成交先合并，日期唯一；ROWS 从首个营业日累计到当日。
WITH Daily AS (SELECT CONVERT(date,OrderedAt) SaleDay,SUM(PaidAmount) DayAmount
 FROM dbo.ShopOrder WHERE Status='COMPLETED' GROUP BY CONVERT(date,OrderedAt))
SELECT SaleDay,DayAmount,SUM(DayAmount) OVER(ORDER BY SaleDay ROWS UNBOUNDED PRECEDING) RunningAmount
FROM Daily ORDER BY SaleDay;
GO
-- 最近三笔已完成订单（含本笔）。同秒按单号排序；最初两笔按实际笔数取均值。
SELECT OrderNo,OrderedAt,PaidAmount,
 CAST(AVG(PaidAmount) OVER(ORDER BY OrderedAt,OrderNo ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS decimal(18,2)) Last3Average
FROM dbo.ShopOrder WHERE Status='COMPLETED' ORDER BY OrderedAt,OrderNo;

-- @Root 所在子树；第 0 层为起点。仅需后代时在外层加 WHERE Depth>0。
CREATE OR ALTER PROCEDURE dbo.usp_CategoryTree @Root int AS
BEGIN
 SET NOCOUNT ON;
 ;WITH Tree AS (
  SELECT CategoryId,ParentId,Name,0 Depth,CAST(Name AS nvarchar(max)) Path,
   CAST(CONCAT('/',CategoryId,'/') AS varchar(max)) Visited FROM dbo.DrinkCategory WHERE CategoryId=@Root
  UNION ALL
  SELECT c.CategoryId,c.ParentId,c.Name,t.Depth+1,CONCAT(t.Path,N' / ',c.Name),
   CONCAT(t.Visited,c.CategoryId,'/') FROM dbo.DrinkCategory c JOIN Tree t ON c.ParentId=t.CategoryId
   WHERE CHARINDEX(CONCAT('/',c.CategoryId,'/'),t.Visited)=0
 )
 SELECT CategoryId,ParentId,Depth,Path FROM Tree ORDER BY Depth,CategoryId OPTION(MAXRECURSION 64);
END;

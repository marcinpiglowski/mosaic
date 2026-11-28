/*
  Procedury POC Mosaic w schemacie app (baza AdventureWorksPOC).
  Skrypt jest idempotentny – można go uruchomić ponownie, np. po resecie bazy:

    sqlcmd -S localhost -E -C -b -f 65001 -d AdventureWorksPOC -i sql\02_procedures.sql

  (-f 65001 = plik w UTF-8; bez tego polskie znaki w procedurach zostaną zepsute)

  Każda procedura ma opis w katalogu backend\catalog\datasources.yaml (odczyt)
  albo backend\catalog\actions.yaml (modyfikacja). Zmiana kolumn = zmiana katalogu.
*/
SET NOCOUNT ON;
-- sqlcmd domyślnie ma QUOTED_IDENTIFIER OFF, a procedura zapamiętuje to ustawienie.
-- Usuwanie z tabel z kolumnami wyliczanymi (Sales.SalesOrderHeader) wymaga ON.
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO

IF SCHEMA_ID(N'app') IS NULL
    EXEC (N'CREATE SCHEMA app');
GO

-- Klienci z gotową nazwą: sklep (Sales.Store) albo osoba (Person.Person).
CREATE OR ALTER PROCEDURE app.GetCustomers
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        c.CustomerID,
        c.AccountNumber,
        COALESCE(s.Name, CONCAT_WS(N' ', p.FirstName, p.LastName)) AS CustomerName,
        CASE WHEN c.StoreID IS NOT NULL THEN N'Sklep' ELSE N'Osoba' END AS CustomerType,
        t.Name AS Territory,
        t.CountryRegionCode AS CountryCode,
        cr.Name AS CountryName,
        COALESCE(o.OrderCount, 0) AS OrderCount
    FROM Sales.Customer AS c
    LEFT JOIN Sales.Store AS s ON s.BusinessEntityID = c.StoreID
    LEFT JOIN Person.Person AS p ON p.BusinessEntityID = c.PersonID
    LEFT JOIN Sales.SalesTerritory AS t ON t.TerritoryID = c.TerritoryID
    LEFT JOIN Person.CountryRegion AS cr ON cr.CountryRegionCode = t.CountryRegionCode
    LEFT JOIN (
        SELECT CustomerID, COUNT(*) AS OrderCount
        FROM Sales.SalesOrderHeader
        GROUP BY CustomerID
    ) AS o ON o.CustomerID = c.CustomerID
    ORDER BY CustomerName;
END;
GO

-- Zamówienia jednego klienta.
CREATE OR ALTER PROCEDURE app.GetOrdersByCustomer
    @CustomerID int
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        h.SalesOrderID,
        h.SalesOrderNumber,
        CAST(h.OrderDate AS date) AS OrderDate,
        CAST(h.ShipDate AS date) AS ShipDate,
        CASE h.Status
            WHEN 1 THEN N'W realizacji'
            WHEN 2 THEN N'Zatwierdzone'
            WHEN 3 THEN N'Oczekuje na towar'
            WHEN 4 THEN N'Odrzucone'
            WHEN 5 THEN N'Wysłane'
            WHEN 6 THEN N'Anulowane'
        END AS Status,
        CASE WHEN h.OnlineOrderFlag = 1 THEN N'Internet' ELSE N'Handlowiec' END AS Channel,
        h.SubTotal,
        h.TaxAmt,
        h.Freight,
        h.TotalDue
    FROM Sales.SalesOrderHeader AS h
    WHERE h.CustomerID = @CustomerID
    ORDER BY h.OrderDate DESC, h.SalesOrderID DESC;
END;
GO

-- Pozycje zamówienia z nazwą produktu.
CREATE OR ALTER PROCEDURE app.GetOrderLines
    @SalesOrderID int
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        d.SalesOrderDetailID,
        d.ProductID,
        p.Name AS ProductName,
        p.ProductNumber,
        d.OrderQty,
        d.UnitPrice,
        CAST(d.UnitPriceDiscount * 100 AS decimal(5, 2)) AS DiscountPct,
        d.LineTotal
    FROM Sales.SalesOrderDetail AS d
    JOIN Production.Product AS p ON p.ProductID = d.ProductID
    WHERE d.SalesOrderID = @SalesOrderID
    ORDER BY d.SalesOrderDetailID;
END;
GO

-- Produkty, opcjonalnie z jednej kategorii (NULL = wszystkie).
CREATE OR ALTER PROCEDURE app.GetProducts
    @CategoryID int = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        p.ProductID,
        p.Name AS ProductName,
        p.ProductNumber,
        pc.ProductCategoryID AS CategoryID,
        pc.Name AS CategoryName,
        ps.Name AS SubcategoryName,
        p.Color,
        p.ListPrice,
        p.StandardCost
    FROM Production.Product AS p
    LEFT JOIN Production.ProductSubcategory AS ps
        ON ps.ProductSubcategoryID = p.ProductSubcategoryID
    LEFT JOIN Production.ProductCategory AS pc
        ON pc.ProductCategoryID = ps.ProductCategoryID
    WHERE @CategoryID IS NULL OR pc.ProductCategoryID = @CategoryID
    ORDER BY p.Name;
END;
GO

-- Sprzedaż i marża per miesiąc wybranego roku (12 wierszy, także miesiące bez sprzedaży).
CREATE OR ALTER PROCEDURE app.GetSalesByMonth
    @Year int
AS
BEGIN
    SET NOCOUNT ON;
    WITH Months AS (
        SELECT MonthNumber FROM (VALUES (1),(2),(3),(4),(5),(6),(7),(8),(9),(10),(11),(12))
            AS m(MonthNumber)
    ),
    Sales AS (
        SELECT
            MONTH(h.OrderDate) AS MonthNumber,
            SUM(d.LineTotal) AS Revenue,
            SUM(d.OrderQty * p.StandardCost) AS Cost,
            COUNT(DISTINCT h.SalesOrderID) AS OrderCount
        FROM Sales.SalesOrderHeader AS h
        JOIN Sales.SalesOrderDetail AS d ON d.SalesOrderID = h.SalesOrderID
        JOIN Production.Product AS p ON p.ProductID = d.ProductID
        WHERE YEAR(h.OrderDate) = @Year
        GROUP BY MONTH(h.OrderDate)
    )
    SELECT
        m.MonthNumber,
        CHOOSE(m.MonthNumber, N'Sty', N'Lut', N'Mar', N'Kwi', N'Maj', N'Cze',
               N'Lip', N'Sie', N'Wrz', N'Paź', N'Lis', N'Gru') AS MonthName,
        CAST(COALESCE(s.Revenue, 0) AS decimal(19, 2)) AS Revenue,
        CAST(COALESCE(s.Revenue - s.Cost, 0) AS decimal(19, 2)) AS Margin,
        CAST(CASE WHEN s.Revenue > 0 THEN 100.0 * (s.Revenue - s.Cost) / s.Revenue END
             AS decimal(9, 2)) AS MarginPct,
        COALESCE(s.OrderCount, 0) AS OrderCount
    FROM Months AS m
    LEFT JOIN Sales AS s ON s.MonthNumber = m.MonthNumber
    ORDER BY m.MonthNumber;
END;
GO

-- Sprzedaż per kategoria produktów w wybranym roku.
CREATE OR ALTER PROCEDURE app.GetSalesByCategory
    @Year int
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        pc.ProductCategoryID AS CategoryID,
        pc.Name AS CategoryName,
        CAST(SUM(d.LineTotal) AS decimal(19, 2)) AS Revenue,
        SUM(d.OrderQty) AS Quantity,
        CAST(SUM(d.LineTotal - d.OrderQty * p.StandardCost) AS decimal(19, 2)) AS Margin
    FROM Sales.SalesOrderHeader AS h
    JOIN Sales.SalesOrderDetail AS d ON d.SalesOrderID = h.SalesOrderID
    JOIN Production.Product AS p ON p.ProductID = d.ProductID
    JOIN Production.ProductSubcategory AS ps ON ps.ProductSubcategoryID = p.ProductSubcategoryID
    JOIN Production.ProductCategory AS pc ON pc.ProductCategoryID = ps.ProductCategoryID
    WHERE YEAR(h.OrderDate) = @Year
    GROUP BY pc.ProductCategoryID, pc.Name
    ORDER BY Revenue DESC;
END;
GO

-- Lata, w których są zamówienia (malejąco – najnowszy rok pierwszy).
CREATE OR ALTER PROCEDURE app.GetOrderYears
AS
BEGIN
    SET NOCOUNT ON;
    SELECT DISTINCT YEAR(OrderDate) AS [Year]
    FROM Sales.SalesOrderHeader
    ORDER BY [Year] DESC;
END;
GO

/*
  Płachty: szerokie źródła z całą encją i kolumnami złączonych tabel, bez parametrów.
  Zawężanie (rok, klient, produkt…) robi backend w pamięci na podstawie filtrów z katalogu,
  więc nowe powiązanie w widoku nie wymaga nowej procedury.
*/

-- Płachta zamówień: nagłówek z klientem, rokiem i terytorium (ok. 31 tys. wierszy).
CREATE OR ALTER PROCEDURE app.GetOrdersSheet
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        h.SalesOrderID,
        h.SalesOrderNumber,
        CAST(h.OrderDate AS date) AS OrderDate,
        YEAR(h.OrderDate) AS OrderYear,
        h.CustomerID,
        COALESCE(s.Name, CONCAT_WS(N' ', p.FirstName, p.LastName)) AS CustomerName,
        CASE WHEN c.StoreID IS NOT NULL THEN N'Sklep' ELSE N'Osoba' END AS CustomerType,
        t.Name AS Territory,
        t.CountryRegionCode AS CountryCode,
        cr.Name AS CountryName,
        CASE h.Status
            WHEN 1 THEN N'W realizacji'
            WHEN 2 THEN N'Zatwierdzone'
            WHEN 3 THEN N'Oczekuje na towar'
            WHEN 4 THEN N'Odrzucone'
            WHEN 5 THEN N'Wysłane'
            WHEN 6 THEN N'Anulowane'
        END AS Status,
        CASE WHEN h.OnlineOrderFlag = 1 THEN N'Internet' ELSE N'Handlowiec' END AS Channel,
        h.SubTotal,
        h.TaxAmt,
        h.Freight,
        h.TotalDue
    FROM Sales.SalesOrderHeader AS h
    JOIN Sales.Customer AS c ON c.CustomerID = h.CustomerID
    LEFT JOIN Sales.Store AS s ON s.BusinessEntityID = c.StoreID
    LEFT JOIN Person.Person AS p ON p.BusinessEntityID = c.PersonID
    LEFT JOIN Sales.SalesTerritory AS t ON t.TerritoryID = h.TerritoryID
    LEFT JOIN Person.CountryRegion AS cr ON cr.CountryRegionCode = t.CountryRegionCode
    ORDER BY h.OrderDate DESC, h.SalesOrderID DESC;
END;
GO

-- Płachta pozycji zamówień: produkt, kategoria, zamówienie i klient (ok. 121 tys. wierszy).
CREATE OR ALTER PROCEDURE app.GetOrderLinesSheet
AS
BEGIN
    SET NOCOUNT ON;
    SELECT
        d.SalesOrderDetailID,
        d.SalesOrderID,
        h.SalesOrderNumber,
        CAST(h.OrderDate AS date) AS OrderDate,
        YEAR(h.OrderDate) AS OrderYear,
        h.CustomerID,
        COALESCE(s.Name, CONCAT_WS(N' ', pp.FirstName, pp.LastName)) AS CustomerName,
        t.Name AS Territory,
        cr.Name AS CountryName,
        d.ProductID,
        p.Name AS ProductName,
        p.ProductNumber,
        pc.ProductCategoryID AS CategoryID,
        pc.Name AS CategoryName,
        ps.Name AS SubcategoryName,
        d.OrderQty,
        d.UnitPrice,
        CAST(d.UnitPriceDiscount * 100 AS decimal(5, 2)) AS DiscountPct,
        d.LineTotal
    FROM Sales.SalesOrderDetail AS d
    JOIN Sales.SalesOrderHeader AS h ON h.SalesOrderID = d.SalesOrderID
    JOIN Sales.Customer AS c ON c.CustomerID = h.CustomerID
    LEFT JOIN Sales.Store AS s ON s.BusinessEntityID = c.StoreID
    LEFT JOIN Person.Person AS pp ON pp.BusinessEntityID = c.PersonID
    LEFT JOIN Sales.SalesTerritory AS t ON t.TerritoryID = h.TerritoryID
    LEFT JOIN Person.CountryRegion AS cr ON cr.CountryRegionCode = t.CountryRegionCode
    JOIN Production.Product AS p ON p.ProductID = d.ProductID
    LEFT JOIN Production.ProductSubcategory AS ps
        ON ps.ProductSubcategoryID = p.ProductSubcategoryID
    LEFT JOIN Production.ProductCategory AS pc
        ON pc.ProductCategoryID = ps.ProductCategoryID
    ORDER BY h.OrderDate DESC, d.SalesOrderID DESC, d.SalesOrderDetailID;
END;
GO

-- Usuwa zamówienie razem z pozycjami i powodami sprzedaży (w jednej transakcji).
-- Zwraca liczbę usuniętych nagłówków (0 = zamówienia już nie było).
CREATE OR ALTER PROCEDURE app.DeleteOrder
    @SalesOrderID int
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    BEGIN TRANSACTION;
        DELETE FROM Sales.SalesOrderHeaderSalesReason WHERE SalesOrderID = @SalesOrderID;
        DELETE FROM Sales.SalesOrderDetail WHERE SalesOrderID = @SalesOrderID;
        DELETE FROM Sales.SalesOrderHeader WHERE SalesOrderID = @SalesOrderID;
        DECLARE @Deleted int = @@ROWCOUNT;
    COMMIT TRANSACTION;
    SELECT @Deleted AS DeletedCount;
END;
GO

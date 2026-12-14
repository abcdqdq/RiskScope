-- Match on observation dates, not on row numbers. Retain provenance for every fill.
CREATE TABLE aligned AS
SELECT f.date,
       i.NoDur, i.Durbl, i.Manuf, i.Enrgy, i.Chems, i.BusEq, i.Telcm, i.Utils,
       i.Shops, i.Hlth, i.Money, i.Other,
       f.market_excess + f.rf AS mkt, f.rf, f.smb, f.hml,
       v.value AS vix, y.value AS dgs10, v.date AS vix_date, y.date AS dgs10_date
FROM stock_factors AS f
LEFT JOIN industry_returns AS i ON f.date = i.date
LEFT JOIN macro AS v ON v.series='vix' AND v.date=(
    SELECT MAX(date) FROM macro WHERE series='vix' AND date<=f.date)
LEFT JOIN macro AS y ON y.series='dgs10' AND y.date=(
    SELECT MAX(date) FROM macro WHERE series='dgs10' AND date<=f.date)
ORDER BY f.date;
CREATE UNIQUE INDEX aligned_date ON aligned(date);

-- Lag after aligning to trading days, before cutting off the warm-up period.
CREATE VIEW panel AS
WITH lagged AS (
    SELECT date, NoDur, Durbl, Manuf, Enrgy, Chems, BusEq, Telcm, Utils,
           Shops, Hlth, Money, Other, mkt, rf, smb, hml, vix, dgs10,
           LAG(vix,1) OVER by_date AS vix_lag,
           LAG(dgs10,2) OVER by_date AS dgs10_lag
    FROM aligned WINDOW by_date AS (ORDER BY date)
)
SELECT * FROM lagged WHERE date BETWEEN '1999-01-01' AND '2025-12-31'
ORDER BY date;

CREATE VIEW quality AS
SELECT COUNT(*) AS trading_days, MIN(date) AS first_day, MAX(date) AS last_day,
       SUM(date<>vix_date) AS vix_fills, SUM(date<>dgs10_date) AS dgs10_fills,
       MAX(julianday(date)-julianday(vix_date)) AS max_age_vix,
       MAX(julianday(date)-julianday(dgs10_date)) AS max_age_dgs10
FROM aligned WHERE date BETWEEN '1999-01-01' AND '2025-12-31';

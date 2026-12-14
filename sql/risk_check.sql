-- Independent replication of the volatility and ES inputs in SQLite.
-- Keep the two portfolios on a common calendar but rank their tails separately.
WITH daily AS (
    SELECT date,
           CASE WHEN vix_lag < 15 THEN 'low'
                WHEN vix_lag >= 25 THEN 'high' ELSE 'mid' END AS regime,
           (NoDur+Durbl+Manuf+Enrgy+Chems+BusEq+Telcm+Utils+Shops+Hlth+Money+Other)/12.0 AS a,
           (Enrgy+BusEq+Money)/3.0 AS b
    FROM panel WHERE date >= '2000-01-01'
), stacked AS (
    SELECT date, regime, 'a' AS portfolio, a AS ret FROM daily
    UNION ALL
    SELECT date, regime, 'b', b FROM daily
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY regime, portfolio ORDER BY ret, date) AS rank_day,
           COUNT(*) OVER (PARTITION BY regime, portfolio) AS n
    FROM stacked
)
SELECT regime, portfolio, COUNT(*) AS days,
       252.0 * (SUM(ret*ret)-SUM(ret)*AVG(ret))/(COUNT(*)-1) AS annual_variance,
       -AVG(CASE WHEN rank_day <= (n+19)/20 THEN ret END) AS es95
FROM ranked
GROUP BY regime, portfolio;

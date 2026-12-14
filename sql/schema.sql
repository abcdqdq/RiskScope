-- The French files store daily returns as percentages. Python converts them once.
CREATE TABLE stock_factors (
    date TEXT PRIMARY KEY,
    market_excess REAL NOT NULL, smb REAL NOT NULL, hml REAL NOT NULL, rf REAL NOT NULL
) WITHOUT ROWID;
CREATE TABLE industry_returns (
    date TEXT PRIMARY KEY,
    NoDur REAL NOT NULL, Durbl REAL NOT NULL, Manuf REAL NOT NULL, Enrgy REAL NOT NULL,
    Chems REAL NOT NULL, BusEq REAL NOT NULL, Telcm REAL NOT NULL, Utils REAL NOT NULL,
    Shops REAL NOT NULL, Hlth REAL NOT NULL, Money REAL NOT NULL, Other REAL NOT NULL
) WITHOUT ROWID;
CREATE TABLE macro (
    series TEXT NOT NULL CHECK(series IN ('vix','dgs10')),
    date TEXT NOT NULL, value REAL NOT NULL,
    PRIMARY KEY (series, date)
) WITHOUT ROWID;
CREATE TABLE sources (
    filename TEXT PRIMARY KEY, url TEXT NOT NULL, sha256 TEXT NOT NULL,
    last_observation TEXT NOT NULL
) WITHOUT ROWID;

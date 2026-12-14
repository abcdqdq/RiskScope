"""Rebuild the fixed-window research database using only Python's standard library."""
import argparse
import csv
from datetime import datetime
import hashlib
from math import isfinite
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RAW = DATA / "raw"
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
IND = "12_Industry_Portfolios_daily_CSV.zip"
FF = "F-F_Research_Data_Factors_daily_CSV.zip"
VIX = "VIX_History.csv"
YIELD = "fredgraph.csv"
URLS = {
    IND: FRENCH + IND, FF: FRENCH + FF,
    VIX: "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
    YIELD: "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10",
}
START, END = "1998-12-01", "2025-12-31"
INDUSTRIES = "NoDur Durbl Manuf Enrgy Chems BusEq Telcm Utils Shops Hlth Money Other".split()


def french_rows(path, columns, section=None):
    """Read exactly one block and reject changes to the source column order."""
    with ZipFile(path) as archive:
        member, = [m for m in archive.namelist() if m.lower().endswith(".csv")]
        lines = iter(archive.read(member).decode("latin1").splitlines())
    if section and not any(line.strip() == section for line in lines):
        raise ValueError(f"{path.name}: section missing")
    header = next((s for s in lines if s.strip().startswith(",")), "")
    if [s.strip() for s in header.split(",")] != [""] + columns:
        raise ValueError(f"{path.name}: unexpected header {header!r}")
    for row in csv.reader(lines):
        if not row:
            break
        date = datetime.strptime(row[0].strip(), "%Y%m%d").date().isoformat()
        values = [float(x) for x in row[1:]]
        if len(values) != len(columns) or any(not isfinite(x) or x in (-99.99, -999) for x in values):
            raise ValueError(f"{path.name}: invalid return on {date}")
        yield (date, *(x / 100 for x in values))


def macro_rows(path, series, date_key, value_key, fmt):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            token = row[value_key].strip()
            if token in ("", "."):
                continue
            date = datetime.strptime(row[date_key], fmt).date().isoformat()
            value = float(token)
            if not isfinite(value) or (series == "vix" and value <= 0):
                raise ValueError(f"{series}: invalid level on {date}")
            yield (date, series, value)


def load(db, raw):
    db.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
    inputs = [
        (FF, "stock_factors", french_rows(raw / FF, ["Mkt-RF", "SMB", "HML", "RF"])),
        (IND, "industry_returns", french_rows(raw / IND, INDUSTRIES,
                                              "Average Value Weighted Returns -- Daily")),
        (VIX, "macro(date,series,value)", macro_rows(raw / VIX, "vix", "DATE", "CLOSE", "%m/%d/%Y")),
        (YIELD, "macro(date,series,value)", macro_rows(raw / YIELD, "dgs10", "observation_date",
                                                       "DGS10", "%Y-%m-%d")),
    ]
    for name, table, rows in inputs:
        records = list(rows)
        digest = hashlib.sha256((raw / name).read_bytes()).hexdigest()
        db.execute("INSERT INTO sources VALUES (?,?,?,?)",
                   (name, URLS[name], digest, max(r[0] for r in records)))
        marks = ",".join("?" for _ in records[0])
        db.executemany(f"INSERT INTO {table} VALUES ({marks})",
                       (r for r in records if START <= r[0] <= END))
    db.executescript((ROOT / "sql/panel.sql").read_text(encoding="utf-8"))


def audit(db):
    metrics = dict(db.execute("SELECT * FROM quality").fetchone())
    print(metrics)
    if (metrics["trading_days"], metrics["first_day"], metrics["last_day"]) != (
            6791, "1999-01-04", END):
        raise ValueError("Trading calendar changed. Review the source before proceeding.")
    if db.execute("SELECT date FROM industry_returns EXCEPT SELECT date FROM stock_factors").fetchone():
        raise ValueError("Unmatched industry date")
    for row in db.execute("SELECT * FROM panel"):
        if any(x is None for x in row) or min(row[k] for k in INDUSTRIES + ["mkt"]) <= -1:
            raise ValueError(f"Invalid return or missing value on {row['date']}")
    if max(metrics["max_age_vix"], metrics["max_age_dgs10"]) > 5:
        raise ValueError("Stale macro series, more than five calendar days")
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("SQLite integrity check failed")


def build(download=False):
    RAW.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=DATA) as tmp:
        staging = Path(tmp)
        if download:
            for name, url in URLS.items():
                print(f"Fetching {name}")
                request = Request(url, headers={"User-Agent": "FinancialRiskResearch/1.0"})
                with urlopen(request, timeout=90) as src, (staging / name).open("wb") as dest:
                    shutil.copyfileobj(src, dest)
        db = sqlite3.connect(staging / "risk.db")
        db.row_factory = sqlite3.Row
        try:
            load(db, staging if download else RAW)
            audit(db)
        finally:
            db.close()
        # Keep the previous snapshot intact if fetching or validation failed.
        if download:
            for name in URLS:
                (staging / name).replace(RAW / name)
        (staging / "risk.db").replace(DATA / "risk.db")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="refresh all four raw sources")
    build(parser.parse_args().download)

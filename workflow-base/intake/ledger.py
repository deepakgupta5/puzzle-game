"""Immutable source revisions. Arrival order and source revision are independent."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime

FIELDS = {"tenant", "case", "source", "revision", "observed", "kind", "data"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS fact (
    tenant TEXT NOT NULL, case_id TEXT NOT NULL, source TEXT NOT NULL,
    revision INTEGER NOT NULL, observed TEXT NOT NULL, kind TEXT NOT NULL,
    payload TEXT NOT NULL, PRIMARY KEY (tenant, case_id, source, revision)
)
"""


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("expected UTC timestamp")
    parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise ValueError("expected YYYY-MM-DDTHH:MM:SSZ")
    return value


def unpack(row):
    if not isinstance(row, dict) or set(row) != FIELDS:
        raise ValueError("unexpected or missing fact fields")
    for name in ("tenant", "case", "source", "kind"):
        if not isinstance(row[name], str) or not row[name].strip():
            raise ValueError(f"missing {name}")
    if type(row["revision"]) is not int or row["revision"] < 1:
        raise ValueError("revision must be a positive integer")
    if not isinstance(row["data"], dict):
        raise ValueError("expected data object")
    payload = json.dumps(row["data"], sort_keys=True, separators=(",", ":"), allow_nan=False)
    return (row["tenant"], row["case"], row["source"], row["revision"],
            timestamp(row["observed"]), row["kind"], payload)


def ingest(path, stream):
    added = repeated = 0
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        for line_number, line in enumerate(stream, start=1):
            try:
                values = unpack(json.loads(line))
                previous = db.execute(
                    "SELECT observed, kind, payload FROM fact WHERE "
                    "tenant=? AND case_id=? AND source=? AND revision=?", values[:4]
                ).fetchone()
                if previous is None:
                    db.execute("INSERT INTO fact VALUES (?,?,?,?,?,?,?)", values)
                    added += 1
                elif previous == values[4:]:
                    repeated += 1
                else:
                    raise ValueError("conflicting source revision")
            except ValueError as error:
                raise ValueError(f"line {line_number}: {error}") from error
    return {"inserted": added, "repeated": repeated}


def snapshot(path, tenant, cutoff):
    timestamp(cutoff)
    sql = """
    SELECT case_id, source, revision, observed, kind, payload FROM (
        SELECT *, row_number() OVER (
            PARTITION BY case_id, source ORDER BY revision DESC
        ) AS position FROM fact WHERE tenant=? AND observed<=?
    ) WHERE position=1 ORDER BY case_id, source
    """
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute(sql, (tenant, cutoff))
        return [dict(tenant=tenant, case=case, source=source, revision=revision,
                     observed=seen, kind=kind, data=json.loads(data))
                for case, source, revision, seen, kind, data in rows]

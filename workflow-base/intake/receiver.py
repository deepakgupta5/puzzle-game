"""Separate receiver database and failure controls for later engine tests."""

import sqlite3
from contextlib import closing

MODES = ("keyed", "lookup", "opaque")
SCHEMA = """
CREATE TABLE IF NOT EXISTS delivery (
    receipt INTEGER PRIMARY KEY, tenant TEXT NOT NULL, action TEXT NOT NULL,
    body TEXT NOT NULL
)
"""


def connect(path, mode):
    if mode not in MODES:
        raise ValueError("unknown receiver mode")
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute(SCHEMA)
            db.execute("CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, mode TEXT)")
            db.execute("INSERT OR IGNORE INTO settings VALUES (1, ?)", (mode,))
            if db.execute("SELECT mode FROM settings WHERE id=1").fetchone()[0] != mode:
                raise ValueError("receiver mode differs from its original contract")
        return db
    except Exception:
        db.close()
        raise


def send(path, mode, tenant, action, body, lose_ack=False):
    with closing(connect(path, mode)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute(
            "SELECT receipt, body FROM delivery WHERE tenant=? AND action=? ORDER BY receipt",
            (tenant, action),
        ).fetchone()
        if mode == "keyed" and previous:
            receipt, old_body = previous
            if old_body != body:
                raise ValueError("key already used for another body")
        else:
            receipt = db.execute("INSERT INTO delivery (tenant,action,body) VALUES (?,?,?)",
                                 (tenant, action, body)).lastrowid
    if lose_ack:
        raise TimeoutError("acknowledgement lost")
    return receipt


def lookup(path, mode, tenant, action):
    with closing(connect(path, mode)) as db:
        if mode == "opaque":
            raise LookupError("receiver does not support lookup")
        return [row[0] for row in db.execute(
            "SELECT receipt FROM delivery WHERE tenant=? AND action=? ORDER BY receipt",
            (tenant, action))]

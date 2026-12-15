from pathlib import Path
import sqlite3

import pandas as pd


def history(run, mode, finished, number, now):
    path = Path(__file__).with_name("history.sqlite")
    if not path.exists():
        path.touch(mode=0o600)

    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS sessions (
            run TEXT, mode TEXT, cow INTEGER, lane INTEGER, turn INTEGER,
            start INTEGER, end INTEGER, liters REAL, PRIMARY KEY (run, cow))""")
        db.executemany("INSERT OR IGNORE INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       [(run, mode, c.cow, c.lane, c.turn, c.start, c.end, c.liters)
                        for c in finished.itertuples()])
        query = """SELECT run, mode, lane, turn, start, end, liters
                   FROM sessions WHERE cow = ? AND (run <> ? OR end <= ?)
                   ORDER BY run DESC"""
        return pd.read_sql_query(query, db, params=[int(number), run, int(now)])

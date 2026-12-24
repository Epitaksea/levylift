"""Warm the database before the server takes visitors.

After a deploy, Render starts the app on a fresh disk, and the first visitor waited 15-25 seconds while the
database was read from disk for the first time. gunicorn.conf.py runs this before the port opens, so Render keeps
sending traffic to the old server until the new one is warm. Reads only: no network, no orders database."""
import sqlite3
import time

import config as C
import data
import engine


def run(budget=120):
    start = time.time()
    db = sqlite3.connect(data.DB)
    done = 0
    for slug, county in C.COUNTIES.items():
        if time.time() - start > budget:
            break
        try:
            rows = db.execute("select id, address, city from homes where county=? and sale_adj is null "
                              "limit 4 offset 500", (slug,)).fetchall()
            for pid, address, city in rows:
                engine.find(f"{address}, {city}")
                engine.suggest(address[:12])
                if not county.get("live_year"):  # Hamilton reads 2026 values live: skip the network
                    engine.analyze(pid, {})
                done += 1
        except Exception as e:  # warming is best-effort; never block a deploy
            print(f"warm-up: {slug} skipped ({e})")
    db.close()
    print(f"warm-up: {done} homes across {len(C.COUNTIES)} counties in {time.time() - start:.1f}s", flush=True)

"""Orders and email signups. These have to survive deploys, so on Render they live in Postgres
(set DATABASE_URL, for example a free Neon database). Without DATABASE_URL, for local runs and tests,
they go in the same SQLite file as the homes.

Each paid order also keeps the exact PDF the customer bought, so a later data rebuild can't change
or break a packet someone already paid for.
"""
import os
import sqlite3

URL = os.getenv("DATABASE_URL", "").strip()
PG = URL.startswith(("postgres://", "postgresql://"))

_ready = False


def _conn():
    if PG:
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(URL, autocommit=True, row_factory=dict_row, connect_timeout=10)
    import data
    c = sqlite3.connect(data.DB)
    c.row_factory = sqlite3.Row
    return c


def _sql(q):
    return q.replace("?", "%s") if PG else q


def _run(q, args=(), fetch=False):
    global _ready
    c = _conn()
    try:
        if not _ready:
            _schema(c)
            _ready = True
        cur = c.execute(_sql(q), args)
        rows = cur.fetchall() if fetch else None
        if not PG:
            c.commit()
        return [dict(r) for r in rows] if rows is not None else None
    finally:
        c.close()


def _schema(c):
    blob = "bytea" if PG else "blob"
    c.execute(f"""create table if not exists orders(session_id text primary key, pid text, email text,
                  amount integer, created timestamp default current_timestamp, fix text, packet {blob},
                  label text)""")
    c.execute("""create table if not exists leads(email text, pid text, area text, kind text,
                 created timestamp default current_timestamp)""")
    if not PG:  # older SQLite files: add the newer columns in place
        cols = [r[1] for r in c.execute("pragma table_info(orders)")]
        for col, kind in (("fix", "text"), ("packet", "blob"), ("label", "text")):
            if col not in cols:
                c.execute(f"alter table orders add column {col} {kind}")
        c.commit()


def add_order(sid, pid, email, amount, fix=""):
    """Record a paid order once; calling again for the same session does nothing."""
    _run("insert into orders(session_id, pid, email, amount, fix) values(?,?,?,?,?) "
         "on conflict(session_id) do nothing", (sid, pid, email, amount, fix or ""))


def get_order(sid):
    rows = _run("select * from orders where session_id=?", (sid,), fetch=True)
    if not rows:
        return None
    o = rows[0]
    if o.get("packet") is not None:
        o["packet"] = bytes(o["packet"])
    return o


def save_packet(sid, pdf, label):
    """Keep the first packet generated for an order; later calls don't overwrite it."""
    _run("update orders set packet=?, label=? where session_id=? and packet is null", (pdf, label, sid))


def add_lead(email, pid, area, kind):
    _run("insert into leads(email, pid, area, kind) values(?,?,?,?)", (email, pid, area, kind))


def counts():
    """For a quick health check: how many orders and signups are stored, and where."""
    o = _run("select count(*) as n from orders", fetch=True)[0]["n"]
    l = _run("select count(*) as n from leads", fetch=True)[0]["n"]
    return {"backend": "postgres" if PG else "sqlite", "orders": o, "leads": l}

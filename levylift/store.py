"""Orders and email signups. These have to survive deploys, so on Render they live in Postgres
(set DATABASE_URL, for example a free Neon database). Without DATABASE_URL, for local runs and tests,
they go in the same SQLite file as the homes.

Each paid order also keeps the exact PDF the customer bought, so a later data rebuild can't change
or break a packet someone already paid for.
"""
import os
import sqlite3
import threading

import re

URL = os.getenv("DATABASE_URL", "").strip()
_m = re.search(r"(postgres(?:ql)?://\S+?)['\"]?(?:\s|$)", URL)  # also accepts a pasted "psql '...'" line
if _m:
    URL = _m.group(1)
PG = URL.startswith(("postgres://", "postgresql://"))
# DATABASE_URL is set but isn't a Postgres address: refuse to quietly fall back to temporary storage.
MISCONFIGURED = bool(URL) and not PG

_ready = False


def _conn():
    if MISCONFIGURED:
        raise RuntimeError("DATABASE_URL is set but isn't a postgresql:// address")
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


_local = threading.local()


def _pg():
    """One reused Postgres connection per thread. Opening a new one costs about a second (the database
    is in another region), and a page can make several calls."""
    c = getattr(_local, "c", None)
    if c is None or c.closed:
        c = _local.c = _conn()
    return c


def _exec(c, q, args, fetch):
    global _ready
    if not _ready:
        _schema(c)
        _ready = True
    cur = c.execute(_sql(q), args)
    rows = cur.fetchall() if fetch else None
    if not PG:
        c.commit()
    return [dict(r) for r in rows] if fetch else cur.rowcount


def _run(q, args=(), fetch=False):
    """Runs one statement. Returns the rows when fetch is true, otherwise how many rows changed."""
    if not PG:
        c = _conn()
        try:
            return _exec(c, q, args, fetch)
        finally:
            c.close()
    import psycopg
    try:
        return _exec(_pg(), q, args, fetch)
    except psycopg.OperationalError:  # the saved connection went stale (idle timeout): reconnect once
        try:
            _local.c.close()
        except Exception:
            pass
        _local.c = None
        return _exec(_pg(), q, args, fetch)


def _schema(c):
    blob = "bytea" if PG else "blob"
    c.execute(f"""create table if not exists orders(session_id text primary key, pid text, email text,
                  amount integer, created timestamp default current_timestamp, fix text, packet {blob},
                  label text, viewed integer, form text, guide {blob})""")
    c.execute("""create table if not exists leads(email text, pid text, area text, kind text,
                 created timestamp default current_timestamp)""")
    c.execute("""create table if not exists misses(query text, state text, city text, source text,
                 created timestamp default current_timestamp)""")
    if PG:  # tables made before a column existed
        c.execute("alter table orders add column if not exists form text")
        c.execute("alter table orders add column if not exists guide bytea")
    if not PG:  # older SQLite files: add the newer columns in place
        cols = [r[1] for r in c.execute("pragma table_info(orders)")]
        for col, kind in (("fix", "text"), ("packet", "blob"), ("label", "text"), ("viewed", "integer"),
                          ("form", "text"), ("guide", "blob")):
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
    for k in ("packet", "guide"):
        if o.get(k) is not None:
            o[k] = bytes(o[k])
    return o


def save_packet(sid, pdf, label, form=None, guide=None):
    """Keep the first packet generated for an order; later calls don't overwrite it. Ohio orders also keep
    the pre-filled DTE 1 fields (`form`, JSON text) and the owner's step-by-step guide (`guide`, PDF)."""
    _run("update orders set packet=?, label=?, form=?, guide=? where session_id=? and packet is null",
         (pdf, label, form, guide, sid))


def save_form(sid, form):
    _run("update orders set form=? where session_id=? and form is null", (form, sid))


def update_form(sid, form):
    """Condition orders: the DTE 1 fields again, now with the requested value worked out from the owner's repairs."""
    _run("update orders set form=? where session_id=?", (form, sid))


def first_view(sid):
    """True the first time an order's success page is shown (so the ad pixel counts each sale once)."""
    return _run("update orders set viewed=1 where session_id=? and viewed is null", (sid,)) == 1


def find_orders(email=""):
    """For the owner's lookup page: orders by buyer email, or the 50 most recent."""
    cols = "session_id, pid, email, amount, created, label"
    if email:
        return _run(f"select {cols} from orders where lower(email)=lower(?) order by created desc", (email,),
                    fetch=True)
    return _run(f"select {cols} from orders order by created desc limit 50", fetch=True)


def add_lead(email, pid, area, kind):
    _run("insert into leads(email, pid, area, kind) values(?,?,?,?)", (email, pid, area, kind))


def counts():
    """For a quick health check: how many orders and signups are stored, and where."""
    o = _run("select count(*) as n from orders", fetch=True)[0]["n"]
    l = _run("select count(*) as n from leads", fetch=True)[0]["n"]
    return {"backend": "postgres" if PG else "sqlite", "orders": o, "leads": l}


def save_miss(query, state, city, source):
    """An address someone searched that we don't have: where people (and the ads) are sending us."""
    _run("insert into misses(query, state, city, source) values (?, ?, ?, ?)",
         (query[:200], state or "", city or "", source[:200]))


def misses_today():
    q = ("select count(*) as n from misses where created >= now() - interval '1 day'" if PG else
         "select count(*) as n from misses where created >= datetime('now', '-1 day')")
    return _run(q, fetch=True)[0]["n"]


def recent_misses(limit=100):
    return _run(f"select query, state, city, source, created from misses order by created desc limit {int(limit)}",
                fetch=True)


def recent_leads(limit=200):
    return _run(f"select email, area, kind, created from leads order by created desc limit {int(limit)}", fetch=True)

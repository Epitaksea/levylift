# Read by gunicorn from the start command (-c gunicorn.conf.py).


def on_starting(server):
    """Runs in the master before the port opens: warm the database so the first visitor after a deploy isn't
    left waiting (see warm.py)."""
    try:
        import warm
        warm.run()
    except Exception as e:
        print(f"warm-up failed: {e}")

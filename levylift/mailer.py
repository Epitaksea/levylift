"""Sending email (the report copy). Uses Resend's HTTP API when RESEND_API_KEY and MAIL_FROM are set in Render;
otherwise does nothing and the email just stays on the list. Never raises."""
import json
import logging
import os
import urllib.error
import urllib.request

API_KEY = os.getenv("RESEND_API_KEY", "")
MAIL_FROM = os.getenv("MAIL_FROM", "")  # e.g. "Levy Lift <hello@levylift.com>" once levylift.com is verified in Resend
log = logging.getLogger(__name__)


def enabled():
    return bool(API_KEY and MAIL_FROM)


def send(to, subject, html, text):
    if not enabled():
        return False
    body = json.dumps({"from": MAIL_FROM, "to": [to], "subject": subject, "html": html, "text": text}).encode()
    req = urllib.request.Request("https://api.resend.com/emails", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json",
                                          # Resend blocks Python's default user agent (Cloudflare error 1010)
                                          "User-Agent": "levylift/1.0 (+https://levylift.com)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return 200 <= r.status < 300
    except urllib.error.HTTPError as e:
        log.error("Couldn't send email to %s: HTTP %s %s", to, e.code, e.read()[:300])
        return False
    except Exception:
        log.exception("Couldn't send email to %s", to)
        return False

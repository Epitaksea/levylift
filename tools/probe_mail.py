"""Does Resend's API accept requests from Python's urllib? Uses a fake key: expect 401/403 for the key, not a block."""
import json, os, urllib.request, urllib.error
out = []
for ua in [None, "levylift/1.0 (+https://levylift.com)"]:
    h = {"Authorization": "Bearer re_fake_key_for_probe", "Content-Type": "application/json"}
    if ua: h["User-Agent"] = ua
    req = urllib.request.Request("https://api.resend.com/emails", method="POST", headers=h,
                                 data=json.dumps({"from": "a@levylift.com", "to": ["b@example.com"], "subject": "x", "text": "x"}).encode())
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            out.append(f"UA={ua or 'Python-urllib default'}: {r.status} {r.read()[:300]}")
    except urllib.error.HTTPError as e:
        out.append(f"UA={ua or 'Python-urllib default'}: HTTP {e.code} {e.read()[:300]}")
    except Exception as e:
        out.append(f"UA={ua or 'Python-urllib default'}: {e}")
for ua in [None, "levylift/1.0 (+https://levylift.com)"]:
    h = {"x-api-key": "sk-ant-fake", "anthropic-version": "2023-06-01", "content-type": "application/json"}
    if ua: h["User-Agent"] = ua
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", method="POST", headers=h,
                                 data=json.dumps({"model": "claude-sonnet-5-5", "max_tokens": 5, "messages": [{"role": "user", "content": "hi"}]}).encode())
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            out.append(f"anthropic UA={ua or 'default'}: {r.status}")
    except urllib.error.HTTPError as e:
        out.append(f"anthropic UA={ua or 'default'}: HTTP {e.code} {e.read()[:200]}")
    except Exception as e:
        out.append(f"anthropic UA={ua or 'default'}: {e}")
print("\n".join(out))
os.makedirs("probe", exist_ok=True); open("probe/mail.txt", "w").write("\n".join(out) + "\n")

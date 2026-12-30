"""Two users, the same claim, against a running stack. Writes both requests and
responses to docs/evidence/two-user-access-test.md (tokens are never written).

    python scripts/two_user_test.py [base_url]
"""

import json
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
PATH = "/claims/CLM-2024-2822/recommendation"


def token(user):
    return subprocess.run([sys.executable, ROOT / "scripts/issue_token.py", user, "--hours", "0.25"],
                          capture_output=True, text=True, check=True).stdout.strip()


def call(headers):
    req = urllib.request.Request(BASE + PATH, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


out = ["# Two-user access test", "", f"Run {datetime.now(UTC):%Y-%m-%d %H:%M:%S} UTC against `{BASE}`.",
       "Claim CLM-2024-2822 is assigned to `adjuster_a` only.", ""]
results = []
for user in ("adjuster_a", "adjuster_b", None):
    status, body = call({"Authorization": f"Bearer {token(user)}"} if user else {})
    results.append(status)
    out += [f"## {user or 'no token'}", "", f"Request: `POST {PATH}`"
            + (f" with a token for `{user}`" if user else " with no Authorization header"),
            "", f"Response: HTTP {status}", "", "```json", json.dumps(body, indent=2), "```", ""]
(ROOT / "docs/evidence/two-user-access-test.md").write_text("\n".join(out))
print(results)
sys.exit(0 if results == [200, 403, 401] else 1)

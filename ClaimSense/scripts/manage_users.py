"""Add, disable and assign adjusters (see docs/runbook). Changes apply without a restart
to a source checkout; a deployed image needs a rebuild and redeploy.

    python scripts/manage_users.py list
    python scripts/manage_users.py add adjuster_d [--role senior_adjuster]
    python scripts/manage_users.py disable adjuster_d
    python scripts/manage_users.py assign adjuster_d CLM-2024-2822
    python scripts/manage_users.py unassign adjuster_d CLM-2024-2822
"""

import argparse
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data/synthetic"


def load(name):
    return json.loads((DATA / name).read_text())


def save(name, value):
    (DATA / name).write_text(json.dumps(value, indent=2) + "\n")


ap = argparse.ArgumentParser()
ap.add_argument("command", choices=["list", "add", "disable", "assign", "unassign"])
ap.add_argument("user_id", nargs="?")
ap.add_argument("claim_id", nargs="?")
ap.add_argument("--role", default="adjuster", choices=["adjuster", "senior_adjuster", "admin"])
a = ap.parse_args()
users, assigned = load("users.json"), load("assignments.json")

if a.command == "list":
    for u, v in sorted(users.items()):
        n = sum(u in x for x in assigned.values())
        print(f"{u:16} {','.join(v['roles']):16} {'active' if v['active'] else 'DISABLED':9} {n} claims")
    raise SystemExit
if not a.user_id:
    ap.error("user_id is required")
if a.command == "add":
    users[a.user_id] = {"roles": [a.role], "active": True}
    save("users.json", users)
else:
    if a.user_id not in users:
        ap.error(f"unknown user {a.user_id}")
    if a.command == "disable":
        users[a.user_id]["active"] = False
        save("users.json", users)
    else:
        if a.claim_id not in assigned:
            ap.error(f"unknown claim {a.claim_id}")
        now = [u for u in assigned[a.claim_id] if u != a.user_id]
        assigned[a.claim_id] = now + ([a.user_id] if a.command == "assign" else [])
        save("assignments.json", assigned)
print("done")

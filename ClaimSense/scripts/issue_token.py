"""Issue a short-lived bearer token for a registered, active user.

    python scripts/issue_token.py adjuster_a [--hours 8]

Needs CLAIMSENSE_JWT_SECRET (environment or .env). Prints the token only.
"""

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import jwt  # noqa: E402

from claimsense.config import load_dotenv  # noqa: E402
from claimsense.paths import app_root  # noqa: E402
from claimsense.store import ClaimStore  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("user_id")
ap.add_argument("--hours", type=float, default=8)
args = ap.parse_args()
load_dotenv()
if not ClaimStore(app_root() / "data/synthetic").user(args.user_id):
    sys.exit(f"{args.user_id} is not an active user (see scripts/manage_users.py)")
secret = os.environ.get("CLAIMSENSE_JWT_SECRET") or sys.exit("CLAIMSENSE_JWT_SECRET is not set")
print(jwt.encode({"sub": args.user_id, "exp": int(time.time() + args.hours * 3600)}, secret, "HS256"))

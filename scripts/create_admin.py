"""Create the first administrator (or promote an existing account). Run on the server:

    python scripts/create_admin.py --email you@example.org --name "Your Name"

You are asked for a password (not shown). For automation set ADMIN_PASSWORD instead.
Use --role expert to provision an expert account.
Use --reset-password to change the password of an existing account.
"""
import argparse
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from werkzeug.security import generate_password_hash  # noqa: E402

from backend.auth import EMAIL_RE  # noqa: E402
from backend.config import Config  # noqa: E402
from backend.services.dblayer import build_db_layer  # noqa: E402
from backend.services.password_policy import check_password, describe_problems  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", required=True)
    ap.add_argument("--name")
    ap.add_argument("--role", choices=["super_admin", "expert"], default="super_admin")
    ap.add_argument("--reset-password", action="store_true")
    args = ap.parse_args()
    email = args.email.strip().lower()
    name = args.name or ("Expert" if args.role == "expert" else "Super Administrator")
    if not EMAIL_RE.match(email):
        print("That email address does not look valid.")
        return 1
    layer = build_db_layer(Config)
    existing = layer.users.get_by_email(email)
    password = None
    if not existing or args.reset_password:
        password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Password: ")
        if not os.getenv("ADMIN_PASSWORD") and password != getpass.getpass("Repeat password: "):
            print("The passwords do not match.")
            return 1
        result = check_password(password, Config.PASSWORD_MIN_LENGTH, email=email, name=name)
        if not result["valid"]:
            print("Choose a stronger password. " + describe_problems(result))
            return 1
    if existing:
        user = existing
        if password:
            layer.users.set_password(user["id"], generate_password_hash(password))
    else:
        user = layer.users.create(email, " ".join(name.split()), generate_password_hash(password))
    layer.db.execute("UPDATE users SET role = ?, is_active = ? WHERE id = ?", (args.role, True, user["id"]))
    action = "expert.cli" if args.role == "expert" else "admin.cli"
    layer.audit.log(None, action, "user", user["id"], {"email": email, "role": args.role})
    portal = "/expert" if args.role == "expert" else "/admin"
    print(f"{'Updated' if existing else 'Created'} {args.role.replace('_', ' ')}: {email}. Sign in at {portal}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

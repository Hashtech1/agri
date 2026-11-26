"""Check the connection between this system and PostgreSQL and tell you, in plain words, what is wrong.

    python scripts/db_check.py

Reads DATABASE_URL from .env. Run it after you create the database, and any time something does not connect.
"""
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import psycopg  # noqa: E402

from backend.config import Config  # noqa: E402
from backend.services.dblayer import REQUIRED_TABLES  # noqa: E402
from backend.services.pg_database import _normalise_url  # noqa: E402

OK, BAD = "  OK   ", "  FAIL "


def explain(err: str) -> str:
    e = err.lower()
    table = [
        ("password authentication failed", "The user name or password is wrong. Check DATABASE_URL. If the password has special characters "
         "(@ : / ? # %) write them as %40 %3A %2F %3F %23 %25, or choose a simpler password."),
        ("does not exist", "That database (or user) does not exist yet. Create it first with database/00_create_database.sql, "
         "and check the name after the last / in DATABASE_URL."),
        ("could not translate host name", "The server name in DATABASE_URL is not found. For PostgreSQL on this same computer use localhost."),
        ("name or service not known", "The server name in DATABASE_URL is not found. For PostgreSQL on this same computer use localhost."),
        ("connection refused", "Nothing is listening at that address and port. Is PostgreSQL running? The default port is 5432 (check it in pgAdmin: "
         "right-click the server > Properties > Connection)."),
        ("timeout", "The server did not answer in time. Check the address, the port, and that a firewall is not blocking it."),
        ("no pg_hba.conf entry", "The server refuses connections from this computer. A PostgreSQL administrator must allow it in pg_hba.conf."),
        ("server does not support ssl", "Your server has no SSL. Add ?sslmode=disable at the end of DATABASE_URL (fine on your own computer)."),
        ("ssl", "There is a problem with SSL. On your own computer add ?sslmode=disable at the end of DATABASE_URL. For a cloud database use ?sslmode=require."),
    ]
    for needle, hint in table:
        if needle in e:
            return hint
    return "See the message above. docs/DATABASE.md has a troubleshooting table."


def main() -> int:
    url = Config.DATABASE_URL
    if not url:
        print(f"{BAD}DATABASE_URL is empty, so the system is using the local SQLite file instead of PostgreSQL.")
        print("        Open .env and set, for example:")
        print("        DATABASE_URL=postgresql://agri_app:YOUR_PASSWORD@localhost:5432/agri_db?sslmode=disable")
        return 1
    parts = urlsplit(url)
    print(f"Server   : {parts.hostname}:{parts.port or 5432}")
    print(f"Database : {parts.path.lstrip('/') or '(none)'}")
    print(f"User     : {parts.username}  (password hidden)")
    try:
        conn = psycopg.connect(_normalise_url(url), connect_timeout=8, prepare_threshold=None)
    except Exception as exc:  # psycopg raises several error types here
        print(f"{BAD}Could not connect.\n        {str(exc).strip().splitlines()[0]}")
        print("        " + explain(str(exc)))
        return 1
    problems = 0
    with conn:
        row = conn.execute("select version(), current_user, current_database()").fetchone()
        ssl = conn.execute("select coalesce((select ssl from pg_stat_ssl where pid = pg_backend_pid()), false)").fetchone()[0]
        print(f"{OK}Connected as '{row[1]}' to database '{row[2]}'  ({'encrypted' if ssl else 'not encrypted'})")
        print(f"        {row[0].split(',')[0]}")
        have = {r[0] for r in conn.execute("select table_name from information_schema.tables where table_schema = 'public'")}
        missing = [t for t in REQUIRED_TABLES if t not in have]
        if missing:
            problems += 1
            print(f"{BAD}{len(missing)} of {len(REQUIRED_TABLES)} tables are missing: {', '.join(missing)}")
            print("        Run database/schema.sql in pgAdmin (Query Tool), or: python scripts/db_apply_schema.py --plain")
        else:
            print(f"{OK}All {len(REQUIRED_TABLES)} tables exist")
            try:  # can the system read and write? (nothing is kept: the test is rolled back)
                with conn.transaction():
                    conn.execute("insert into system_settings (key, value) values ('__connection_test__', 'x')")
                    conn.execute("delete from system_settings where key = '__connection_test__'")
                    raise psycopg.Rollback()
                print(f"{OK}This user can read and write the tables")
            except psycopg.errors.InsufficientPrivilege:
                problems += 1
                print(f"{BAD}This user may not write to the tables (permission denied).")
                print(f"        Run the GRANT lines at the end of database/schema.sql for user '{row[1]}', or run the schema while connected as that user.")
            n = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
            farmers = n("select count(*) from users where role = 'farmer'")
            print(f"{OK}Data: {farmers} farmers, {n('select count(*) from farms')} farms, "
                  f"{n('select count(*) from analyses')} plant checks / recommendations")
            admins = n("select count(*) from users where role = 'super_admin' and is_active")
            if admins:
                print(f"{OK}{admins} active Super Administrator(s)")
            else:
                print("  NOTE  No Super Administrator yet. Create one:  python scripts/create_admin.py --email you@example.org --name \"Your Name\"")
    print("\nEverything the system needs is in place. Start it with:  python -m backend.app" if not problems else "\nFix the items marked FAIL, then run this check again.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

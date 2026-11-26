# Moving Smart Agriculture from SQLite to Supabase

## What changed

| | Before | After |
|---|---|---|
| Database | `data/history.db` (SQLite file) | Supabase Postgres |
| Tables | `users`, `reset_tokens`, `analyses` (created by Python code) | the same three, plus farmer-portal, admin, catalog, audit and expert-knowledge tables, created by the files in `supabase/migrations/` (22 in total) |
| Switch | none | set `DATABASE_URL` in `.env`. Empty = SQLite still works |
| Login / sessions / history API | unchanged | unchanged (the app keeps its own accounts; Supabase is used as the database only) |

New files: `supabase/migrations/*.sql`, `backend/services/pg_database.py`, `scripts/db_apply_schema.py`, `scripts/migrate_sqlite_to_supabase.py`.
Edited: `config.py`, `app.py`, `requirements.txt`, `.env.example`, `.gitignore`, `tests/`.

Schema notes: timestamps are `timestamptz`, `payload` is `jsonb`, emails are unique case-insensitively, deleting a user deletes their history and reset tokens. **Row Level Security is on with no policies**, and `anon`/`authenticated` are revoked, so the public Supabase API keys can never read password hashes or history. Only your Flask server (which uses the database password) can.

## Using plain Postgres instead (no Supabase)
Same app, same SQL file. Install Postgres, then:
```bash
createdb agri
```
Set `DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/agri?sslmode=disable` in `.env`, run `python scripts/db_apply_schema.py`, then start the app. (Without `sslmode=disable` the app adds `sslmode=require`, which a local server usually doesn't support.) Steps 5 to 7 below apply unchanged.

## 1. Create the Supabase project
1. Sign in at https://supabase.com and click **New project**.
2. Choose a name, a region close to your users, and a **database password**. Save it in a password manager; you need it below.
3. Wait about 2 minutes until the project is ready.

## 2. Get the connection string
1. Click **Connect** at the top of the project page.
2. Choose **Session pooler** and copy the URI. It looks like:
   `postgresql://postgres.<project-ref>:[YOUR-PASSWORD]@aws-0-<region>.pooler.supabase.com:5432/postgres`
3. Replace `[YOUR-PASSWORD]` with your database password. If the password contains characters like `@ : / # ?`, URL-encode them (`@` becomes `%40`).

Why Session pooler: the direct connection (`db.<ref>.supabase.co`) is IPv6-only unless you buy the IPv4 add-on, and many home/office networks have no IPv6. The session pooler works everywhere on IPv4. The app also works with the transaction pooler (port 6543).

## 3. Connect the app
```bash
cd agri
cp .env.example .env
```
Edit `.env` and set:
```
DATABASE_URL=postgresql://postgres.<project-ref>:<PASSWORD>@aws-0-<region>.pooler.supabase.com:5432/postgres
```
Never commit `.env` (it is already in `.gitignore`).

## 4. Create the tables (pick one)
**A. SQL Editor (no install).** Supabase dashboard > **SQL Editor** > New query > paste the migration files in order: `20260101000000_init_agri.sql`, `20260102000000_farmer_portal.sql`, `20260103000000_admin_reminders_links.sql`, and `20260104000000_expert_knowledge.sql`.

**B. Script.**
```bash
pip install -r requirements.txt
python scripts/db_apply_schema.py
```

**C. Supabase CLI.**
```bash
supabase login
supabase link --project-ref <project-ref>
supabase db push
```
Check: dashboard > **Table Editor** shows 22 tables: `users`, `reset_tokens`, `analyses`, `farmer_profiles`, `farms`, `plantings`, `activities`, `growth_records`, `harvests`, `notifications`, `audit_logs`, `system_settings`, `disease_catalog`, `crop_catalog`, `knowledge_articles`, `recommendations`, `ai_models`, `knowledge_sources`, `diagnosis_knowledge`, `disease_treatments`, `disease_preventions`, `knowledge_revisions`.

Then create the first Super Administrator: `python scripts/create_admin.py --email you@example.org` (see docs/ADMIN_PORTAL.md). The crop catalog fills itself the first time the app starts.

## 5. Copy your old data (optional)
Only needed if you have accounts/history in `data/history.db` that you want to keep.
```bash
python scripts/migrate_sqlite_to_supabase.py                    # uses data/history.db
python scripts/migrate_sqlite_to_supabase.py --skip-anonymous   # skip history saved before accounts existed
```
It keeps IDs, so history stays linked to the right users, and it is safe to re-run (no duplicates). Users keep their passwords, because the hashes are copied as they are.

## 6. Run it
```bash
python -m backend.app
```
The log should say `Database: Postgres (Supabase)`. Open http://127.0.0.1:5000, create an account, run an analysis, then look in **Table Editor** > `users` / `analyses` to see the rows.

Production:
```bash
gunicorn "backend.app:create_app()"
```
Docker: pass the variable instead of a volume:
```bash
docker build -t smart-agri .
docker run -p 5000:5000 -e DATABASE_URL="postgresql://..." -e SECRET_KEY=<long random> smart-agri
```
Each gunicorn worker opens up to `DB_POOL_SIZE` (default 5) connections. With 2 workers that is 10, well within Supabase's free-tier limits.

## 7. Tests
`pytest` runs on SQLite as before. To run the same 68 tests on Postgres, use a **throwaway** database (the tests create users and wipe history; never point this at production):
```bash
TEST_DATABASE_URL=postgresql://postgres@localhost:5432/agri_test pytest
```
(Apply the schema to that database first.) Both backends were run before delivery and pass the same suite.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `password authentication failed` | Wrong database password, or it needs URL-encoding. Reset it in Project Settings > Database |
| `could not translate host name` / network unreachable | You used the direct connection on an IPv4-only network. Use the Session pooler string |
| `Tenant or user not found` | Pooler username must be `postgres.<project-ref>`, not just `postgres` |
| `relation "users" does not exist` | Step 4 was not run |
| Timeout at start | Project paused (free tier pauses after inactivity). Resume it in the dashboard |
| Want to go back to SQLite | Empty `DATABASE_URL` in `.env`; the SQLite file is untouched |

## Before going live
- Set `SECRET_KEY`, `COOKIE_SECURE=1`, `APP_BASE_URL` and SMTP (see the main README).
- Turn on backups: Supabase free tier has none; paid plans have daily backups.
- Rotate the database password if it was ever pasted in chat or committed.

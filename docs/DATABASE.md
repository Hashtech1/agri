# PostgreSQL + pgAdmin: set up the database and connect the system

You will end up with three things talking to each other:

```
 pgAdmin  (the window where YOU look at and edit data)  ─┐
                                                         ├──►  PostgreSQL database "agri_db"
 The system (farmer portal + admin console, Python)    ──┘      (22 tables, created by database/schema.sql)
```
pgAdmin and the system do not talk to each other. Both connect to the same PostgreSQL database.

**Files you need (all in the `database/` folder)**
| File | What it does |
|---|---|
| `00_create_database.sql` | Step 1: creates the database user `agri_app` and the empty database `agri_db` |
| `schema.sql` | Step 2: creates all 22 tables (safe to run again, never deletes data) |
| `seed_crop_catalog.sql` | Optional: fills the crop list (the system also does this by itself on first start) |
| `useful_queries.sql` | Ready-made queries for pgAdmin: counts, farmers, reports, plant checks, reminders, admin actions, maintenance |

Supabase users: skip this page and use `docs/SUPABASE_SETUP.md`.

---

## 1. Install PostgreSQL and pgAdmin
- **Windows / macOS:** download the installer from postgresql.org (the "EDB" installer). Tick **pgAdmin 4** when asked. When it asks for the `postgres` password, choose one and **write it down**. Keep the default port **5432**.
- **Ubuntu / Debian:** `sudo apt install postgresql`, then install pgAdmin 4 from pgadmin.org (the apt repository instructions are on their download page).
- Check that it runs: open pgAdmin. If it asks for a master password, that is only for pgAdmin itself.

## 2. Connect pgAdmin to the server
1. In pgAdmin's left panel right-click **Servers > Register > Server…**
2. Tab **General**: Name = `Local PostgreSQL`.
3. Tab **Connection**: Host `localhost`, Port `5432`, Maintenance database `postgres`, Username `postgres`, Password = the one from step 1. Tick **Save password**.
4. **Save**. A green server appears. (Labels differ a little between pgAdmin versions.)

## 3. Create the database user and database
1. Open `database/00_create_database.sql` in a text editor and **change the password** on the `create role` line. Use 12+ characters; avoid `@ : / ? #`.
2. In pgAdmin click your server, then the **postgres** database under Databases, then **Tools > Query Tool**.
3. Click the folder icon, open `00_create_database.sql`, and press **Execute (F5)**. Do it once only.
4. Right-click **Databases > Refresh**. You should now see **agri_db**.

## 4. Create the tables
1. Right-click **agri_db > Query Tool**. (Make sure the title says agri_db, not postgres.)
2. Open `database/schema.sql` and press **Execute (F5)**. The Messages tab says *Query returned successfully*.
3. Expand **agri_db > Schemas > public > Tables** (right-click Tables > Refresh). You should see **22 tables**.
4. Optional: open and run `database/seed_crop_catalog.sql` the same way.

It is safe to run `schema.sql` again at any time. It only creates what is missing.
If you run it while connected as `postgres` instead of `agri_app`, that is fine: it gives `agri_app` permission automatically (as long as you kept the name `agri_app`).

## 5. Connect the system
1. Install Python 3.11 or newer. Open a terminal in the project folder (`agri`) and run:
   ```
   python -m venv venv
   venv\Scripts\activate          (Windows)      source venv/bin/activate   (macOS / Linux)
   pip install -r requirements.txt
   ```
2. Copy the settings file: `copy .env.example .env` (Windows) or `cp .env.example .env`.
3. Open `.env` and set this line (use YOUR password from step 3):
   ```
   DATABASE_URL=postgresql://agri_app:YOUR_PASSWORD@localhost:5432/agri_db?sslmode=disable
   ```
   How to read it: `postgresql://` **user** `:` **password** `@` **server** `:` **port** `/` **database name** `?sslmode=disable`
   - `sslmode=disable` is right on your own computer. For a database on another server or in the cloud use `sslmode=require`.
   - If the password contains special characters, write them like this: `@`→`%40`  `:`→`%3A`  `/`→`%2F`  `?`→`%3F`  `#`→`%23`  `%`→`%25`  space→`%20`.

## 6. Check the connection
```
python scripts/db_check.py
```
It prints a line for each thing it tests and explains any problem in plain words:
```
  OK   Connected as 'agri_app' to database 'agri_db'
  OK   All 22 tables exist
  OK   This user can read and write the tables
  NOTE No administrator yet. Create one: python scripts/create_admin.py ...
```

## 7. Create the first Super Administrator and start the system
```
python scripts/create_admin.py --email you@example.org --name "Your Name"
python -m backend.app
```
Open **http://127.0.0.1:5000/farmer** (farmers) and **http://127.0.0.1:5000/admin** (Super Administrators).
Register a test farmer, then go back to pgAdmin: right-click the **users** table > **View/Edit Data > All Rows**. The new person is there. (pgAdmin: Tables > users, and refresh.)

If the system starts with an error saying tables are missing, you skipped step 4 or ran it on the wrong database.

## 8. Look at your data in pgAdmin
- **See a table:** right-click it > View/Edit Data > All Rows.
- **Run a question:** open `database/useful_queries.sql`. **Highlight one query** and press F5 (do not run the whole file). Queries that change data are marked CHANGES DATA.
- **See how the tables connect:** right-click **agri_db > ERD For Database** (pgAdmin's diagram tool).
- **Do not edit `users.password_hash`** by hand. Passwords are stored as hashes; use the app, or `python scripts/create_admin.py --email … --reset-password`.

## 9. Move old data from the SQLite version
If you used the system before with its built-in SQLite file (`data/history.db`):
```
python scripts/migrate_sqlite_to_supabase.py
```
The name says Supabase but it works with any PostgreSQL. It copies every table, keeps IDs and passwords, and can be run again safely.

## 10. Backups
- **pgAdmin:** right-click **agri_db > Backup…**, Format **Custom**, choose a file name. Restore: create an empty database, right-click it > **Restore…**.
- **Terminal:** `pg_dump -h localhost -U agri_app -d agri_db -F c -f agri_backup.dump`
Back up before every upgrade and on a schedule (daily is common).

## 11. Database on another computer or in the cloud
- Use that server's address instead of `localhost`, its port, and `sslmode=require`.
- On your own server, PostgreSQL only accepts remote connections if `listen_addresses` and `pg_hba.conf` allow it, and the firewall allows port 5432. Do **not** open port 5432 to the whole internet; allow only the machines that need it.
- Use a strong, unique password for `agri_app`. It is the key to every farmer's data.
- The same `DATABASE_URL` goes in the `.env` of the machine that runs the system.

## 12. If something goes wrong
| What you see | What it means / what to do |
|---|---|
| `password authentication failed` | Wrong password in `.env`. Special characters must be written as in step 5 |
| `database "agri_db" does not exist` | Step 3 was not run, or the name in `.env` has a typo |
| `Connection refused` | PostgreSQL is not running or the port is wrong. Check the port in pgAdmin (server > Properties > Connection) |
| `could not translate host name` | The server name is wrong. On your own computer use `localhost` |
| `server does not support SSL` | Add `?sslmode=disable` to `DATABASE_URL` |
| `these tables are missing` | Run `schema.sql` on **agri_db** (step 4) |
| `permission denied for table …` | The user in `.env` cannot use the tables. Re-run `schema.sql` (it grants access to `agri_app`), or run the `GRANT` lines at its end for your user |
| pgAdmin shows no tables | Right-click Tables > **Refresh**, and check you are inside agri_db > Schemas > **public** |
| `python scripts/db_check.py` says DATABASE_URL is empty | `.env` is missing or the line is wrong. The system then silently uses SQLite |
| Everything works but you see old data missing | You are connected to a different database than before. Run `db_check.py` and read the Database line |

Always start with `python scripts/db_check.py`; it finds most problems in seconds.

## 13. The 22 tables
| Table | Holds | Linked to |
|---|---|---|
| `users` | every account: email, name, password hash, role (farmer / super_admin / expert), active or disabled | |
| `reset_tokens` | password-reset links (hashed) | users |
| `farmer_profiles` | phone, district, language (en / rw), email and SMS choices | users |
| `farms` | farms with place, size, soil, water | users |
| `plantings` | "crops": a crop planted on a farm, dates, status | users, farms |
| `activities` | farm tasks and whether done | users, farms, plantings |
| `growth_records` | growth stage, height, health notes | users, plantings |
| `harvests` | quantity, quality, price | users, plantings |
| `analyses` | plant-check and crop-advice results (no photos) | users, plantings |
| `notifications` | reminders and whether they were emailed / texted | users |
| `audit_logs` | every administrator action | |
| `system_settings` | registration switch, announcement, reminder limits | |
| `disease_catalog` | administrator edits to disease advice | |
| `crop_catalog` | crops with English and Kinyarwanda names | |
| `knowledge_articles` | "Farming tips" guides | |
| `recommendations` | advice shown to matching farmers | |
| `ai_models` | administrator notes about each model file | |
| `knowledge_sources` | agricultural reference sources and publication details | users |
| `diagnosis_knowledge` | disease/crop-specific diagnostic information maintained by experts | disease_catalog, crop_catalog, knowledge_sources, users |
| `disease_treatments` | disease/crop-specific treatment methods and safety information | disease_catalog, crop_catalog, knowledge_sources, users |
| `disease_preventions` | disease/crop-specific prevention guidance | disease_catalog, crop_catalog, knowledge_sources, users |
| `knowledge_revisions` | snapshots of expert knowledge changes | users |

```mermaid
erDiagram
    users ||--o{ reset_tokens : has
    users ||--o| farmer_profiles : has
    users ||--o{ farms : owns
    users ||--o{ analyses : runs
    users ||--o{ notifications : receives
    farms ||--o{ plantings : contains
    farms ||--o{ activities : has
    plantings ||--o{ activities : "may relate to"
    plantings ||--o{ growth_records : has
    plantings ||--o{ harvests : has
    plantings ||--o{ analyses : "plant checks saved to"
```
Deleting a user deletes their farms, crops, tasks, notes, harvests, plant checks and reminders. Deleting a crop keeps its plant checks (they just lose the link).

## 14. Updating later
`schema.sql` only creates what is missing; it does not change existing tables. When a future version of the system needs a change, it will come with a new numbered file (for example `20260104…sql`) to run once. **Back up first.**

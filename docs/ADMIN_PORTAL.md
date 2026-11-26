# Admin Console

Open **/admin** (for example http://127.0.0.1:5000/admin). It has its own sign-in page and a different, denser design from the farmer portal. Farmer accounts cannot enter it.

## Create the first Super Administrator
Nobody can sign up for administrator access. Create the first Super Administrator on the server:

```bash
python scripts/create_admin.py --email you@example.org --name "Your Name"
```
You are asked for a password (not shown). Use `--role expert` to provision an expert. Use `--reset-password` to change an existing account's password. Add Super Administrator and expert accounts later from the console.

## Administrator access
The system has one administrator role: **Super Administrator**. It includes all Admin Console permissions: farmer and catalog management, content and advice editing, analytics and reports, account management, expert provisioning, settings, and reminder controls. Existing regular administrator accounts are promoted to Super Administrator when the role-removal migration is applied.

You cannot change your own role or disable yourself, and the system keeps at least one active Super Administrator.

## What each section does
- **Dashboard:** farmers, farms, hectares, plant checks, charts, top problems, latest admin activity.
- **Farmers / Farms:** search, open details, disable or enable accounts (a disabled farmer is signed out at once), delete (super only).
- **Crop catalog:** names in English and Kinyarwanda, category, typical days to harvest (fills the expected harvest date for farmers). For crops the AI model knows, the **ideal ranges** used by the crop advisor can be adjusted; "built-in" values are always shown and can be restored.
- **Disease catalog:** edit the advice farmers see (summary, symptoms, what to do, organic and chemical options, prevention), separately for English and Kinyarwanda. Reset to built-in at any time. The list of diseases comes from the AI model and cannot be changed here, and English names stay fixed so reports stay consistent.
- **Knowledge:** articles shown to farmers under "Farming tips" (draft or published).
- **Recommendations:** short advice shown on farmers' home page, optionally only for farmers growing a certain crop, in a district, within dates.
- **AI models:** files, size, date, SHA-256 fingerprint, your version and notes, held-out accuracy of the crop model, and 30-day usage of the disease model. **Replacing or switching model files is done on the server, not in the browser,** because model files can run code when loaded.
- **Detection analytics:** checks by problem, outcome, crop, district and confidence; CSV export without names or emails.
- **Reports:** farms by district, crops planted, harvests; CSV downloads (the farmers file contains personal data and is logged).
- **Super Administrators and experts:** view staff accounts; Super Administrators can add other Super Administrators, disable staff, and remove expert access.
- **Audit log:** every administrator action, newest first, with who, what, when and from which address. Entries cannot be edited or deleted in the console.
- **Settings:** open/close registration, default language, announcement banner (English and Kinyarwanda), reminder switches and limits.

## Security notes
- Every admin route is checked on the server; hiding a button is never the only protection.
- Sign-in uses the same protections as the farmer portal (rate limits, strong-password rules, session protection).
- Admin sessions end when the browser closes.
- Put the site behind HTTPS and set `COOKIE_SECURE=1` before going live.

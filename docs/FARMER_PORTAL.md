# Farmer Portal

Open **/farmer**. It has its own sign in, create-account, forgot-password and reset-password screens, in **English and Kinyarwanda**. The admin console lives at /admin and looks different on purpose.

## What a farmer can do
| Screen | What it does |
|---|---|
| Home | Greeting, counts, "needs your attention" tips, advice from the agriculture office, announcement banner, coming-up tasks, harvests due, recent plant checks |
| My farms / My crops | Register farms and crops. Crops show how many plant checks were saved to them |
| Tasks, Growth notes, Harvests | Plan work, record growth, record harvests (income is worked out) |
| Diagnose a plant | Photo check with the AI model. Choose one of your crops and the result is **saved to that crop record**; each crop card lists its checks |
| Past diagnoses | Every earlier check and crop recommendation, with the farm it was saved to |
| Crop advisor | Crop recommendation from soil and weather, weather auto-fill from a town name |
| Farming tips | Guides published by administrators |
| Reports | Yearly totals per farm, printable, CSV downloads |
| Notifications | Reminders for tasks due within the lead time, overdue tasks, harvests within 7 days |
| My profile | Phone, district, language, and email / SMS reminder choices |

## Languages
Switch with the English | Kinyarwanda buttons (top bar and sign-in page). The choice is saved to the account and applies to the screens, to advice and recommendations from the server, to dashboard tips, notifications and reminder emails or SMS.
Crops are always stored by their English name and shown in the farmer's language using the crop catalog.

**Important: the Kinyarwanda text is a draft.** It was written without a native-speaker review. Before farmers rely on it, have a Kinyarwanda speaker and an agronomist check:
- the screen text: `tools/build_i18n.py` (then run `python tools/build_i18n.py` to regenerate `static/farmer/i18n.js`)
- server messages: `backend/services/i18n.py`
- disease advice: `knowledge/diseases.rw.json` (or edit it in Admin Console > Disease catalog)
- Kinyarwanda crop names and notes: Admin Console > Crop catalog.
Some Kinyarwanda names are left as the English or technical name where no well-known term was certain.

## How it fits the system
- Accounts, sessions, CSRF and rate limits are shared with the admin console (`/api/auth/*`).
- Farmer API: `/api/farmer/*` (`backend/farmer.py`); storage in `backend/services/farmer_store.py` (SQLite and Postgres).
- Front end: `templates/farmer/portal.html`, `static/farmer/farmer.css`, `farmer.js`, `i18n.js` (plain JavaScript, no build step).
- The old page at `/` still works. Reset emails open the farmer portal.

## Not included
- Languages other than English and Kinyarwanda (French was removed on request).
- Weather alerts by SMS or email.

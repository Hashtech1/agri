# Smart Agriculture: AI Plant Disease Detection and Recommendation

A web application that helps farmers and agronomy students with two connected jobs:

1. **Diagnose a plant problem from a leaf photo**, then get a risk level, treatment options, prevention steps and a follow-up plan that take the crop, current weather and soil into account.
2. **Choose the right crop** for given soil and climate, with the top three matches, an explanation of each factor, and fertiliser and soil corrections.

The classifiers decide *what* the problem is. A reference knowledge base and a rule-based recommendation engine decide *what to do about it*.

---

## What's new in version 2

| Area | Version 1 | Version 2 |
|---|---|---|
| Disease result | One label, one canned sentence | Top-3 with probabilities, **confident / uncertain / not recognised** states, Grad-CAM heat map |
| Advice | 10 hard-coded strings | Structured knowledge base: symptoms, causes, immediate actions, organic and chemical options, prevention, follow-up, when to call an expert |
| Risk | None | Risk level from disease type, model confidence and **live weather** |
| Context | Image only | Crop, location (weather) and soil values change the advice |
| Crop advice | One crop name | Top-3 crops, per-factor fit against the crop's usual range, fertiliser and pH advice |
| Inputs | Typed by hand | **Weather auto-fill** from a town name or device location (Open-Meteo) |
| Safety | None | Withholds chemical advice on uncertain results, photo quality checks, upload validation |
| History | Browser memory | SQLite, **private to each account** (photos are never stored) |
| Accounts | None | **Sign up, sign in, sign out, forgotten and reset password**, password rules enforced on the server |
| Engineering | Hard-coded Windows paths, 3 inconsistent model file names | Config module, service layer, tests, Docker, evaluation reports |

## How it works

```
 leaf photo + crop + location + soil (optional)
          │
          ▼
 ┌───────────────────┐   top-3 + confidence    ┌──────────────────────┐
 │ DiseaseService    │ ──────────────────────► │ RecommendationEngine │
 │ MobileNetV3-Small │   status, Grad-CAM      │  knowledge/          │
 │ quality checks    │                         │  diseases.json       │
 └───────────────────┘                         └──────────▲───────────┘
                                                          │ weather alerts,
 ┌───────────────────┐  current conditions                │ crop + soil links
 │ WeatherService    │ ───────────────────────────────────┤
 │ Open-Meteo        │                                    │
 └───────────────────┘                         ┌──────────┴───────────┐
 ┌───────────────────┐  fit per factor         │ Diagnosis + advice   │
 │ CropService       │ ───────────────────────►│ JSON → web UI        │
 │ Random Forest     │  (knowledge/            └──────────────────────┘
 └───────────────────┘   crop_requirements.json)
```

### Decision states for a diagnosis

| State | Rule (defaults) | What the user sees |
|---|---|---|
| Confident | top score ≥ 60% **and** gap to second choice ≥ 12 points | Diagnosis plus full advice |
| Uncertain | top score 40–60%, or two close candidates | Diagnosis as a lead, chemical options hidden, "also possible" list |
| Not recognised | top score < 40% | No diagnosis, instructions to retake the photo |

The thresholds are configurable (`.env.example`). After you evaluate your model, use `reports/disease_calibration.json` to pick values that match how often the model is actually right at each confidence level.

### Risk level

`score = base_risk × (0.6 + 0.4 × confidence) + weather bonus`, then low (below 0.38), moderate, or high (0.62 and above). Base risk reflects how damaging and hard to control the problem is (viruses have no cure, so they score higher than aphids). The weather bonus applies when current temperature and humidity match the conditions that favour that problem.

## Project structure

```
backend/
  app.py                  Flask app factory and API routes
  config.py               Paths, thresholds and limits (environment overridable)
  services/
    disease_service.py    Image validation, inference, quality checks, Grad-CAM
    crop_service.py       Top-N crops, fit analysis, fertiliser and pH advice
    recommendation.py     Knowledge-base advice, risk, weather and crop links
    weather_service.py    Open-Meteo geocoding and weather, with caching
    database.py           SQLite access and per-user history (no images)
    users.py              Accounts and password-reset tokens
    password_policy.py    Password rules (length, upper, lower, number, symbol)
    ratelimit.py          Sliding-window rate limiter
    mailer.py             Password-reset email (SMTP, or logged when SMTP is not set)
  auth.py                 Sign-up / sign-in / reset routes, sessions, CSRF, security headers
knowledge/
  diseases.json           Reference advice for each disease / pest class
  crop_requirements.json  Usual range per crop, built from the dataset
models/                   Trained model files
templates/ static/        Web interface (static/auth.js holds the account screens)
scripts/                  Dataset preparation, training, evaluation, inspection
reports/                  Metrics written by the evaluation scripts
tests/                    Automated tests
docs/v1-screenshots/      Screenshots of the original interface
```

## Quick start

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m backend.app
```

Open http://127.0.0.1:5000.

Production: `gunicorn "backend.app:create_app()"`.
Docker: `docker build -t smart-agri . && docker run -p 5000:5000 -v agri-data:/app/data smart-agri`.

## Farmer portal and Admin Console
Open `/farmer` for the farmer portal (English and Kinyarwanda): farms, crops, tasks, growth notes, harvests, plant checks saved to crops, reports and reminders by email and SMS. See [docs/FARMER_PORTAL.md](docs/FARMER_PORTAL.md) and [docs/REMINDERS.md](docs/REMINDERS.md).

Open `/admin` for the Admin Console (farmers, farms, catalogs, advice, AI model registry, analytics, reports, Super Administrators, expert accounts, audit log, settings). Create the first Super Administrator with `python scripts/create_admin.py`. See [docs/ADMIN_PORTAL.md](docs/ADMIN_PORTAL.md).

Open `/expert` for the Expert Portal. Expert accounts must be provisioned by a super administrator; public registration does not grant expert access. Experts can manage cited diagnosis, treatment, prevention, and recommendation knowledge for the disease labels supported by the model. See [docs/EXPERT_PORTAL.md](docs/EXPERT_PORTAL.md). The knowledge is not yet integrated into automated diagnoses or Farmer Portal display.
## Database: SQLite, PostgreSQL (pgAdmin) or Supabase

By default the app uses a local SQLite file. Set `DATABASE_URL` in `.env` to use PostgreSQL instead.
- **PostgreSQL with pgAdmin:** [docs/DATABASE.md](docs/DATABASE.md). Files in `database/`: `00_create_database.sql`, `schema.sql` (all 22 tables), `useful_queries.sql`. Check the connection with `python scripts/db_check.py`.
- **Supabase:** [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md).

## API

All responses are JSON with `"ok": true|false`. Errors return `{"ok": false, "error": "message"}` with a user-safe message, plus `"fields"` for form errors.

Every endpoint except those marked public needs a signed-in session cookie. Every `POST` and `DELETE` also needs an `X-CSRF-Token` header, using the token returned by `/api/auth/me` (the web page does this for you).

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Service status (public) |
| GET | `/api/meta` | Crop list, disease classes, thresholds (public) |
| GET | `/api/auth/me` | Session state and CSRF token (public) |
| POST | `/api/auth/register` | Create an account and sign in. JSON: `name, email, password, confirm` |
| POST | `/api/auth/login` | Sign in. JSON: `email, password, remember` |
| POST | `/api/auth/logout` | Sign out |
| POST | `/api/auth/forgot` | Request a reset link. JSON: `email`. Always answers the same way |
| GET | `/api/auth/reset-check?token=` | Is this reset link still valid? |
| POST | `/api/auth/reset` | Set a new password. JSON: `token, password, confirm` |
| POST | `/api/analyze` | **Diagnosis and advice.** Multipart: `image` (required), `crop`, `lat`, `lon`, `N`, `P`, `K`, `ph` |
| POST | `/api/crop` | Crop recommendation. JSON: `N, P, K, temperature, humidity, ph, rainfall` |
| GET | `/api/weather?city=Kigali` or `?lat=&lon=` | Current weather and 90-day climate summary |
| GET, DELETE | `/api/history` | List or clear saved results |
| GET | `/api/history/<id>` | One saved result |
| POST | `/predict`, `/predict-disease` | Version 1 endpoints, kept for compatibility |

```bash
curl -F image=@leaf.jpg -F crop=maize -F lat=-1.95 -F lon=30.06 http://127.0.0.1:5000/api/analyze
curl -H "Content-Type: application/json" \
     -d '{"N":90,"P":42,"K":43,"temperature":21,"humidity":82,"ph":6.5,"rainfall":200}' \
     http://127.0.0.1:5000/api/crop
```

## Accounts and security

**Screens:** sign in, create account, forgotten password, and choose a new password (opened from the emailed link). The sign-up and reset forms show a live checklist and strength meter.

**Password rules** (checked in the browser for feedback and again on the server, which is the authority):

- at least 8 characters (`PASSWORD_MIN_LENGTH`), at most 128
- an uppercase letter, a lowercase letter, a number, and a symbol
- must not contain the name part of your email, and must not be a commonly used password
- a reset must choose a password different from the current one

**What protects accounts**

| Protection | How |
|---|---|
| Password storage | Hashed with scrypt. Plain passwords are never stored or logged |
| Sessions | Signed, `HttpOnly`, `SameSite=Lax` cookie. A new session starts at every sign-in. "Keep me signed in" lasts `SESSION_DAYS` |
| Password change | Resetting a password signs out every other session of that account |
| Sign-in errors | "Incorrect email or password" for both unknown emails and wrong passwords, with equal response time |
| Brute force | 5 failed sign-ins per email in 15 minutes triggers a temporary block (applies to unknown emails too), plus per-IP limits |
| Reset links | Random, stored only as a hash, valid 30 minutes, usable once, and a new request cancels the old one |
| Forgot-password answer | Identical whether or not the email has an account. Mail is sent in the background |
| CSRF | Token required on every state-changing request |
| Browser hardening | Content-Security-Policy (scripts from this site only), `X-Frame-Options`, `nosniff`, no-store caching for the API |
| Privacy | History is private to each account. The page is wiped on sign-out |

**Password-reset email.** Set the `SMTP_*` values in `.env` to send real email. Without them the reset link is written to the server log, which is enough for development. For a local demo only, `DEV_SHOW_RESET_LINK=1` shows the link on screen. Never enable it in production, because it would let anyone take over any account.

**Before you put this on the internet**

1. Set `SECRET_KEY`, `APP_BASE_URL`, `COOKIE_SECURE=1` and `BEHIND_PROXY=1` (if behind a proxy), and serve over HTTPS.
2. Configure SMTP so reset emails are delivered.
3. Rate limits and sign-in blocks are kept in memory per process. With several gunicorn workers each keeps its own counts. Use a shared store such as Redis if you scale out.
4. Reset links contain a token in the URL, so it can appear in web-server access logs. It expires in 30 minutes and works once, but do not ship logs to untrusted places.
5. There is no email verification yet, so anyone can register an address they do not own. Add verification before relying on emails for anything important.

**Upgrading an existing install.** Starting the app adds the new `users` tables and a `user_id` column to your existing `history.db` automatically. History saved before accounts existed belongs to nobody and will not appear for any user. The older standalone diagnosis screen has been removed; farmers use `/farmer` for diagnosis, crop advice, history, and farm management.

## Model performance

**Crop model** (`python scripts/train_crop_model.py`, results in `reports/crop_metrics.json`): 99.6% accuracy on a held-out 20% and in 5-fold cross-validation. This dataset is very clean and evenly balanced, so treat the figure as a sign the model learned the data, not as a promise of field accuracy.

**Disease model**: run the evaluation to measure it on your own test split. It writes accuracy, macro F1, per-class results, a confusion matrix and a confidence calibration table to `reports/`.

```bash
python scripts/evaluate_disease_model.py
```

Quote those numbers in any report. Version 1 shipped without them, and in testing the model gave a low-confidence answer on a leaf outside its training data, which is why the "uncertain" and "not recognised" states exist.

**Supported crops (recommendation):** apple, banana, blackgram, chickpea, coconut, coffee, cotton, grapes, jute, kidneybeans, lentil, maize, mango, mothbeans, mungbean, muskmelon, orange, papaya, pigeonpeas, pomegranate, rice, watermelon.

**Disease classes:** Anthracnose, Aphids, Fall Armyworm, Healthy, Leaf Curl Virus, Mites, Mosaic Virus, Powdery Mildew, Shoot and Fruit Borer, Thrips. The model is not crop-specific, so the crop you choose is used to check plausibility, not to filter the model.

## Retraining

```bash
pip install -r requirements-train.txt
python scripts/prepare_disease_dataset.py --cache <huggingface cache folder>   # build the dataset
python scripts/clean_disease_duplicates.py                                      # remove duplicates, then split
python scripts/train_disease_model.py --tag candidate                           # writes models/*_candidate.*
python scripts/evaluate_disease_model.py --tag candidate                        # compare against the current model
```

Training never overwrites the model the app uses. To promote a better model, copy `disease_mobilenetv3_candidate.pth` and `disease_classes_candidate.json` over the `finetuned` files.

To add crops to the recommender, add rows to `dataset/Crop_recommendation.csv`, then run `python scripts/train_crop_model.py --save` and `python scripts/build_crop_requirements.py`.

## Extending the knowledge base

Each disease in `knowledge/diseases.json` has the same fields (`category`, `base_risk`, `symptoms`, `immediate_actions`, `organic_options`, `chemical_options`, `prevention`, `see_expert_if`, `risk_conditions`, `commonly_affected_crops`). A test checks that every class the model can output has a complete entry, so adding a class to the model fails the tests until its advice is written.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The suite covers accounts (password rules, sign-up, sign-in, lockout, reset flow, session invalidation, CSRF, headers, per-user history), the API, input and upload validation, decision thresholds, recommendation rules (weather, crop and soil links), crop fit analysis, weather parsing, history, and knowledge-base completeness.

## Limitations and responsible use

- The advice is general integrated pest management guidance. **It has not been reviewed by an agronomist.** Have it reviewed against your national guidance before real-world use. Dosages are deliberately left out because they depend on product, crop and country.
- Chemical options are described generically. Always use products registered in your country and follow the label.
- A photo classifier can be wrong, especially for crops, symptoms or photo styles it has not seen. The app says so and withholds chemical advice when unsure.
- Accounts have no email verification, roles or two-factor sign-in yet (see "Accounts and security").
- Weather needs an internet connection. If it fails, the diagnosis still works without it.
- Photos are processed in memory and are not saved. History stores only the result text.

## Ideas for next steps

- Add more disease data (for example PlantVillage) and a crop-aware model, then re-evaluate.
- Localise the interface and advice (for example Kinyarwanda, French, Swahili).
- Add crops common in your region to the recommender, with locally collected data.
- Email verification, change-password and delete-account pages, and optional two-factor sign-in.

## Credits

Crop data: Crop Recommendation dataset (Kaggle). Disease images: DigiGreen Crop_Disease_Images (Hugging Face). Weather: Open-Meteo. Model: MobileNetV3-Small (torchvision).

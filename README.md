# CampusPulse — University Event Discovery & Management Platform

**CampusPulse** is a full-stack Django web application for university campus event discovery and management. Students can browse events, RSVP, check in via rotating QR codes or 6-digit PINs, leave verified reviews, and receive personalized recommendations. Event managers can create and publish events, run secure 10-second rotating attendance sessions, export Excel reports, manage photo galleries, publish retrospectives, and use optional Gemini AI assistants.

> **Note:** This is a development setup guide. It is not intended for production deployment.

---

## Key Features

### For Students
- **Event Discovery:** Browse upcoming, ongoing, and completed events with category badges, spot countdowns, and venue details.
- **Personalized Recommendations:** Events ranked by department, year, declared interests, and registration velocity.
- **One-Click RSVP & Bookmarks:** Reserve spots with database-level locking to prevent oversubscription.
- **Secure 10-Second Check-In:**
  - Camera-based QR code scanner.
  - 6-digit rotating PIN fallback for devices without cameras.
  - Rate limiting against brute-force attacks.
- **Verified Attendee Reviews:** 1–5 star ratings and written feedback, restricted to students with confirmed check-in records.
- **Gemini FAQ Assistant** *(optional):* Context-grounded Q&A using approved event data.
- **Natural-Language Search** *(optional):* Translates plain-English queries into structured filters via Gemini AI.

### For Event Managers
- **Event Lifecycle Management:** Create, preview, publish, cancel, and mark events completed. Manage FAQs, capacity limits, eligibility criteria, and deadlines.
- **AI-Assisted Event Generator** *(optional):* Generate titles, summaries, descriptions, FAQs, and tags from a short idea prompt.
- **Duplicate & Collision Detection:** Title similarity (Jaccard + Levenshtein) and venue/time conflict detection.
- **Real-Time Attendance Control Center:**
  - HMAC-SHA256 QR tokens and deterministic 6-digit PINs rotating every 10 seconds.
  - Animated countdown bar and live statistics (RSVPs, checked-in, absent, turnout %).
- **Statistical Turnout Prediction:** Historical parametric model with transparent sample size and standard deviation; reports insufficient data when N < 3.
- **Excel Attendance Reports (.xlsx):** Frozen headers, auto-filters, summary KPIs, and formula injection protection.
- **Photo Galleries & EXIF Metadata:** Upload photos with MIME validation, safe filenames, and GPS extraction.
- **Post-Event Retrospectives:** Official summaries with real database metrics.
- **Organizer Credits:** Credit faculty chairs, student leads, and logistics teams.

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.10+, Django 4.2 LTS |
| **Database** | SQLite (default, zero-config) or MySQL via PyMySQL |
| **Frontend** | Django templates, HTML5, CSS3, Vanilla JavaScript (ES6+) |
| **QR Engine** | Pure JavaScript SVG/Canvas generator + HTML5 Video scanner |
| **Excel Export** | openpyxl |
| **AI** *(optional)* | Google Gemini API (primary + backup key failover) |

---

## Project Structure

```
campuspulse/
├── manage.py                        # Django management entry point
├── campuspulse_project/             # Django project settings, URLs, WSGI
│   ├── settings.py                  # Configuration (reads .env via python-dotenv)
│   ├── urls.py                      # URL routing (clean + legacy .php compatibility)
│   └── wsgi.py
├── campuspulse_app/                 # Main Django application
│   ├── models.py                    # Data models (User, Event, RSVP, Attendance, etc.)
│   ├── views.py                     # Views and JSON API endpoints
│   ├── tests.py                     # Automated test suite (16 tests)
│   ├── admin.py                     # Django admin configuration
│   ├── backends.py                  # Email-or-username authentication backend
│   ├── middleware.py                # CSRF header middleware
│   ├── context_processors.py        # Template context globals
│   ├── services/                    # Business logic modules
│   │   ├── qr.py                    # 10-second rotating token & PIN generator
│   │   ├── attendance_stats.py      # Statistical turnout prediction
│   │   ├── excel_exporter.py        # .xlsx report generator
│   │   ├── exif_helper.py           # Image EXIF GPS extractor
│   │   ├── gemini.py                # Gemini API client with dual-key failover
│   │   ├── rate_limiter.py          # Brute-force protection
│   │   ├── recommendations.py       # Personalized event scoring engine
│   │   └── similarity.py            # Duplicate event & conflict detector
│   ├── management/commands/
│   │   └── seed_data.py             # Demo data seeder
│   └── migrations/                  # Django database migrations
├── templates/                       # Django HTML templates
│   ├── base.html                    # Base layout with navigation
│   ├── index.html                   # Landing page
│   ├── events.html                  # Event discovery catalog
│   ├── event_detail.html            # Event detail with FAQ, gallery, reviews
│   ├── login.html / register.html   # Authentication pages
│   ├── student/                     # Student dashboard, checkin, profile, review
│   └── manager/                     # Manager dashboard, attendance, gallery, etc.
├── public/
│   ├── assets/                      # Static files (CSS, JavaScript)
│   │   ├── css/                     # style.css, components.css
│   │   └── js/                      # app.js, qrcode.min.js, attendance-*.js, ai-assistant.js
│   └── uploads/                     # User-uploaded covers and photos (MEDIA_ROOT)
├── database/
│   ├── schema.sql                   # Reference MySQL schema (from original PHP version)
│   └── seed.sql                     # Reference seed data (from original PHP version)
├── requirements.txt                 # Python dependencies
├── .env.example                     # Environment variable template (copy to .env)
├── .gitignore                       # Git exclusions
└── db.sqlite3                       # SQLite development database
```

---

## Prerequisites

- **Python 3.10** (tested with 3.10.4; Python 3.11 and 3.12 are also compatible with Django 4.2)
- **pip** (included with Python)
- **Git** *(optional, for cloning)*

No XAMPP, PHP, Apache, or MySQL is required for the default SQLite configuration.

---

## Setup Instructions (Windows CMD)

### 1. Create and activate a virtual environment

```bat
py -3.10 -m venv .venv310
.venv310\Scripts\activate.bat
```

### 2. Install dependencies

```bat
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the example file and edit it:

```bat
copy .env.example .env
```

Open `.env` in a text editor and set at minimum:

```ini
DJANGO_SECRET_KEY=your-generated-secret-key-here
DJANGO_DEBUG=True
```

**Generate a strong secret key** using one of these methods:

```bat
python -c "from django.utils.crypto import get_random_string; print(get_random_string(50))"
```

Or in a Python shell:

```python
from django.utils.crypto import get_random_string
print(get_random_string(50))
```

Paste the generated value into `DJANGO_SECRET_KEY` in your `.env` file.

> **Important:** `.env` contains secrets and must never be committed to version control. It is already listed in `.gitignore`.

### 4. Run database migrations

```bat
python manage.py migrate
```

This creates all required tables in `db.sqlite3`. The existing database already contains migrations and demo data; this command is safe to run repeatedly.

### 5. Seed demo data *(optional)*

If you want pre-populated demo accounts and events:

```bat
python manage.py seed_data
```

This creates demo accounts with password `Password123!`:

| Role | Email |
|------|-------|
| Event Manager | `manager@campus.edu` |
| Event Manager 2 | `manager2@campus.edu` |
| Student | `student@campus.edu` |
| Student 2 | `maya@campus.edu` |

### 6. Create a Django superuser *(optional)*

To access the Django admin panel at `/admin/`:

```bat
python manage.py createsuperuser
```

### 7. Start the development server

```bat
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

---

## Environment Variables

All settings are read from `.env` via `python-dotenv`. See [`.env.example`](.env.example) for the full template.

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DJANGO_SECRET_KEY` | **Yes** | *(none — generates temporary key in dev)* | Cryptographic signing key. Must be set for production. |
| `DJANGO_DEBUG` | No | `True` | Set to `False` for production. |
| `USE_MYSQL` | No | `0` | Set to `1` to use MySQL instead of SQLite. |
| `CP_DB_NAME` | No | `campuspulse` | MySQL database name (only when `USE_MYSQL=1`). |
| `CP_DB_USER` | No | `root` | MySQL username. |
| `CP_DB_PASS` | No | *(empty)* | MySQL password. |
| `CP_DB_HOST` | No | `127.0.0.1` | MySQL host. |
| `CP_DB_PORT` | No | `3306` | MySQL port. |
| `GEMINI_API_KEY` | No | *(empty)* | Google Gemini API key for AI features. |
| `GEMINI_API_KEY_BACKUP` | No | *(empty)* | Backup Gemini key (automatic failover on 429 errors). |
| `GEMINI_MODEL` | No | `gemini-1.5-flash` | Gemini model name. |

---

## Running Tests

### System check

```bat
python manage.py check
```

### Full test suite

```bat
python manage.py test --verbosity=2
```

Expected result: **16 tests, 0 failures, 0 errors.**

The test suite covers:
- QR token rotation and HMAC cryptographic verification
- Manual PIN code format validation
- String similarity and Jaccard heuristics
- Excel formula injection sanitization
- EXIF GPS coordinate conversion
- Authentication workflow (registration, login, logout)
- Public page accessibility
- RSVP and bookmark toggle APIs
- Attendance session creation and check-in API
- Attendance predictor (sufficient and insufficient data)
- Duplicate check API
- Excel attendance export

---

## Troubleshooting

### `Warning: DJANGO_SECRET_KEY not set; using temporary development secret key.`
Create a `.env` file with a generated `DJANGO_SECRET_KEY` (see setup step 3). The application still runs in development mode with a temporary key, but sessions will not persist across restarts.

### `ModuleNotFoundError: No module named 'dotenv'`
Install dependencies: `pip install -r requirements.txt`

### `ImproperlyConfigured: DJANGO_SECRET_KEY must be set in production environments.`
This error only occurs when `DJANGO_DEBUG=False` and no secret key is configured. Set `DJANGO_SECRET_KEY` in `.env` before disabling debug mode.

### Tests fail with `AttributeError: 'super' object has no attribute 'dicts'`
This typically indicates an unsupported Python version (e.g., Python 3.14). Use Python 3.10–3.12 with Django 4.2.

### Static files (CSS/JS) not loading
Ensure you are running the development server with `DEBUG=True`. Static files are served from `public/assets/` as configured in `settings.py`.

### MySQL connection refused
If using `USE_MYSQL=1`, ensure MySQL is running and the credentials in `.env` are correct. The default SQLite configuration requires no external database server.

---

## Notes

- **Database:** The SQLite database `db.sqlite3` contains existing development data. Do not delete it unless you intend to start fresh with `python manage.py migrate` and `python manage.py seed_data`.
- **Legacy SQL files:** `database/schema.sql` and `database/seed.sql` are retained as reference from the original PHP implementation. The Django app uses its own ORM migrations and `seed_data` management command.
- **AI features are optional:** All core functionality works without Gemini API keys. AI-assisted features (event generation, FAQ assistant, natural-language search, retrospective polishing) gracefully degrade when keys are not configured.

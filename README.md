# SegFault-secure-course-portal

CS456 Mini Group Project 2 - Team SegFault

A simple course portal with login, sessions, and role-based access. Students can submit assignments and view their own grades. The instructor can grade submissions and manage student accounts. If you're not logged in you can only see the home page and login page.

## Setup

You need Docker Desktop installed and running
```commandline
docker compose down -v
docker compose up --build
```
Go to http://localhost:8000

Ctrl+C stops it.
To reset the database run: `docker compose down -v`

## Setup without Docker
Needs Python 3.12+

Mac/Linux:
```commandline
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_users
python manage.py collectstatic --noinput
python manage.py runserver 8000
```

Windows:
```commandline
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_users
python manage.py collectstatic --noinput
python manage.py runserver 8000
```
In Command Prompt use `venv\Scripts\activate.bat`

## Demo accounts
| Username | Password        | Role    | Group |
|----------|-----------------|---------|-------|
| admin    | `adminpassword` | Teacher | Admin |
| user1    | `password1`     | Student | User  |
| user2    | `password2`     | Student | User  |

`seed_users` also creates one sample assignment, so a student can submit right away.

## Pages
- Anyone: home page (`/`) and log in (`/login/`)
- Students: assignments (`/assignments/`) and my submissions (`/dashboard/`), where they can view, edit and delete only their own work
- Instructor (admin): instructor dashboard (`/instructor/`) to grade submissions, create assignments and lock or unlock student accounts

After logging in, the home page shows the links for your role.

## Specification
The specification document (team, QAS and security requirements) is in [`docs/SegFault-MP2.1-Specification.pdf`](docs/SegFault-MP2.1-Specification.pdf).

## Running the tests
With Docker (while the app is running):
```commandline
docker compose exec web python manage.py test portal
```

Without Docker (with the venv activated):
```commandline
python manage.py test portal
```

## Notes
- Security headers (CSP, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`) are set in `config/settings.py`. The CSP only allows files from the site itself, so put CSS and JavaScript in static files, never inline `<style>`/`<script>` or `style=""` attributes.
- Static files are served by WhiteNoise because DEBUG is off. Re-run `python manage.py collectstatic --noinput` after changing any static file (Docker does it on build).
- `SESSION_COOKIE_SECURE` is off because the app runs on plain HTTP at localhost. Turning it on without HTTPS would stop login from working. It should be turned on if the app is ever served over HTTPS.
- The database is SQLite, so lockout counting is safe from lost updates but not row-locked. If many login attempts are sent at the exact same moment, a few extra guesses can get through before the lock is saved. Once the lock is set, every later attempt is blocked for the full 15 minutes.

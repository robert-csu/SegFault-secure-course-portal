# SegFault Secure Course Portal

A Django course portal for student assignment submissions and instructor grading. Students can manage their own submissions and view grades; instructors can create assignments, grade work, and manage student accounts.

Developed by Team SegFault. The project emphasizes role-based authorization, session handling, and practical security testing.

## Features

- Student and instructor roles with separate workflows
- Assignment submission management, with students limited to their own work
- Instructor tools for grading, creating assignments, and locking or unlocking accounts
- Login lockout after five failed attempts, lasting 15 minutes
- Session ID rotation at login, 15-minute idle expiry, and an eight-hour absolute timeout
- Security headers including a same-origin Content Security Policy
- Automated Django tests for authorization, login protections, and session behavior

See the [project specification](docs/SegFault-MP2.1-Specification.md) for security requirements and their corresponding tests.

## Run with Docker

You need Docker Desktop or another Docker Compose installation.

```sh
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000). Stop the app with Ctrl+C, or run `docker compose down` in another terminal.

To reset the demo database and remove its stored data, run:

```sh
docker compose down -v
```

## Run without Docker

Python 3.12 or newer is required.

**macOS/Linux**

```sh
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_users
python manage.py collectstatic --noinput
python manage.py runserver 8000
```

**Windows PowerShell**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_users
python manage.py collectstatic --noinput
python manage.py runserver 8000
```

In Windows Command Prompt, activate the environment with `venv\Scripts\activate.bat`.

## Demo accounts

`seed_users` creates sample accounts and an assignment so you can try the student workflow.

| Username | Password | Role |
|---|---|---|
| `admin` | `adminpassword` | Instructor |
| `user1` | `password1` | Student |
| `user2` | `password2` | Student |

These credentials are for local demonstration only. Do not reuse them or deploy the application with seeded accounts.

## Run the tests

With Docker, while the app is running:

```sh
docker compose exec web python manage.py test portal
```

Without Docker, with the virtual environment activated:

```sh
python manage.py test portal
```

## Security and scope

This is an educational project configured for local HTTP use, not a production deployment. The session cookie's `Secure` flag is disabled for localhost because the app does not use HTTPS; enable HTTPS and review deployment settings before hosting it. The SQLite database is suitable for the demo, but simultaneous login attempts may race while recording account lockouts.

The app sets security headers and uses Django's CSRF protection. Its seeded accounts and passwords are intentionally public demo values and must not be used in a real deployment.

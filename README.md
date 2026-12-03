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
python manage.py runserver 8000
```

Windows:
```commandline
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_users
python manage.py runserver 8000
```
In Command Prompt use `venv\Scripts\activate.bat`

## Demo accounts
| Username | Password        | Role    | Group |
|----------|-----------------|---------|-------|
| admin    | `adminpassword` | Teacher | Admin |
| user1    | `password1`     | Student | User  |
| user2    | `password2`     | Student | User  |

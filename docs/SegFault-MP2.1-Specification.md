---
title: "CS456 Mini Group Project 2, Part 1: Specification"
---

**Team name:** SegFault

**Members:** Robert O'Neil, Tyler Orwa, Dacovney Brochu, Sam Berman

**GitHub repository:** <https://github.com/robert-csu/SegFault-secure-course-portal>

# Quality Attribute Scenarios

## QAS 1: A student tries to access things they shouldn't

| QAS Component    | Description |
|------------------|-------------|
| Source           | An authenticated student acting maliciously. |
| Stimulus         | Changes the submission ID in the URL to open, edit, or delete another student's submission. Sends a request to an instructor-only page. Adds a grade field to their own submission form. |
| Environment      | The system runs normally. The student is logged in with a valid session. |
| Artifact         | Submission pages, instructor pages, and the authorization checks in the views. |
| Response         | The system checks the logged-in user from the session against the owner of the submission and the user's role, denies the request, and ignores any grade value sent by a student. |
| Response Measure | 100% of requests for another student's submission return 404. 100% of student requests to instructor pages return 403. No data from other students is shown, and no grade is ever changed by a student account. |

## QAS 2: An attacker guesses passwords

| QAS Component    | Description |
|------------------|-------------|
| Source           | An unauthenticated outside attacker. |
| Stimulus         | Repeatedly submits login attempts with guessed passwords for the admin account. |
| Environment      | The system runs normally. The attacker is not logged in. |
| Artifact         | The login page and authentication module. |
| Response         | The system shows the same error for every failed attempt and temporarily locks the account after repeated failures. |
| Response Measure | After 5 failed attempts, the account is locked for 15 minutes. 0 logins succeed during the lockout, even with the correct password. The error message is identical whether or not the username exists, whether or not the password is correct, and whether or not the account is locked. |

## QAS 3: A stolen or left-behind session is reused

| QAS Component    | Description |
|------------------|-------------|
| Source           | An attacker who has obtained a user's session cookie, or who uses a shared computer after the user. |
| Stimulus         | Sends requests with the old session cookie after the user logged out, after the user left the session idle, or with a session ID planted before the user logged in. |
| Environment      | The system runs normally over HTTP on localhost. |
| Artifact         | The session store, session cookie, login and logout handling. |
| Response         | The system issues a new random session ID at login, keeps session state only on the server, and deletes or expires the server-side session so the old cookie no longer works. |
| Response Measure | 100% of requests with a cookie from a logged-out, idle (15 minutes) or 8-hour-old session are redirected to the login page. The session ID before login is never the session ID after login. |

# Security Requirements

| # | Requirement | Where and how it is enforced |
|---|-------------|------------------------------|
| R1 | After 5 consecutive failed login attempts for a username, the system shall reject every login for that username for 15 minutes, including attempts with the correct password. | `CustomAuthenticationForm.clean()` in `portal/forms.py` counts failures per username in the `LoginAttempt` table and sets `locked_until` to 15 minutes ahead. Locked attempts are rejected before the password is checked. |
| R2 | Every failed login (unknown username, wrong password, locked account, or deactivated account) shall show the same error message. | `portal/forms.py` raises Django's single `get_invalid_login_error()` in every failure case. The lock counter applies to unknown usernames too, so lockout does not reveal which accounts exist. |
| R3 | On successful login, the system shall issue a new random session ID and store session state only on the server. | Django's `login()` rotates the session key (`cycle_key`). Sessions use Django's database session backend (`django.contrib.sessions`), so the cookie holds only the random ID and all state lives in the `django_session` table. |
| R4 | The session cookie shall be `HttpOnly` and `SameSite=Strict`, and a session shall expire after 15 minutes without activity or 8 hours after login, whichever comes first. | `config/settings.py`: `SESSION_COOKIE_HTTPONLY`, `SESSION_COOKIE_SAMESITE = "Strict"`, `SESSION_COOKIE_AGE = 900` with `SESSION_SAVE_EVERY_REQUEST`. `portal/middleware.py` (`AbsoluteSessionTimeoutMiddleware`) logs out sessions older than 8 hours using the login time saved in `portal/signals.py`. |
| R5 | Logout shall accept only a POST with a valid CSRF token and shall delete the server-side session, so the old cookie cannot reach any protected page. | `LogoutView` in `portal/urls.py` (POST only) calls `logout()`, which flushes the session row. `CsrfViewMiddleware` requires the token. |
| R6 | Every page except the home page and the login page shall require an authenticated session; anonymous requests shall be redirected to the login page and shall change no data. | `LoginRequiredMiddleware` in `config/settings.py` protects every view by default. Only `home` and the login/logout views are marked `login_not_required`. |
| R7 | A student shall be able to view, edit, and delete only their own submissions; a request for any other submission ID shall return 404, the same as an ID that does not exist. | `get_own_submission()` in `portal/access.py` looks up the submission with `student=request.user`, the user taken from the session. All student submission views in `portal/views.py` go through it. |
| R8 | Only users in the Admin group shall be able to grade submissions, create assignments, or lock and unlock student accounts; all other users shall get 403, and a grade value sent by a student shall be ignored. | The `instructor_required` decorator in `portal/views.py` checks the session user's group and raises `PermissionDenied` (403). The student `SubmissionForm` in `portal/forms.py` only accepts the `text` field, so a posted `grade` is discarded. |

Each requirement is covered by automated tests in `portal/tests.py` (`python manage.py test portal`).

# Running the application

See `README.md` in the repository. The app runs at <http://localhost:8000> with `docker compose up --build`, or with a Python 3.12+ venv on Windows, macOS, or Linux. Seeded accounts: `user1` / `password1` and `user2` / `password2` (students), `admin` / `adminpassword` (instructor).

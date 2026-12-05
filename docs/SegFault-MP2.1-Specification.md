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
| Response Measure | 100% of requests with a cookie from a logged-out session, or from a session idle for 15 minutes, are redirected to the login page. The session ID before login is never the session ID after login. |

# Security Requirements

| # | Requirement | Where and how it is enforced | Verified by (`portal/tests.py`) |
|---|-------------|------------------------------|------------------|
| R1 | After 5 consecutive failed login attempts for a username, the system shall reject every login for that username for 15 minutes, including attempts with the correct password. | `CustomAuthenticationForm.clean()` in `portal/forms.py` counts failures per username in the `LoginAttempt` table and sets `locked_until` 15 minutes ahead. Locked attempts are rejected before the password is checked. | `test_five_failures_rejects_correct_password`, `test_lock_expires_after_15_minutes` |
| R2 | The login page shall show the same error message for every failed login, whether the username is unknown, the password is wrong, or the account is locked. | `portal/forms.py` raises Django's single `get_invalid_login_error()` in every failure case. Unknown usernames are counted and locked too, so lockout does not reveal which accounts exist. | `test_wrong_password_and_unknown_user_look_identical`, `test_locked_error_matches_wrong_password_error` |
| R3 | On successful login, the system shall issue a new session ID that differs from any session ID the client held before login. | Django's `login()` rotates the session key (`cycle_key`). Session IDs are random and state is kept only on the server in the `django_session` table (database session backend). The cookie is `HttpOnly` and `SameSite=Strict` (`config/settings.py`). | `test_session_key_changes_on_login` |
| R4 | A session with no requests for 15 minutes shall be expired, and its next request shall be redirected to the login page. | `SESSION_COOKIE_AGE = 900` with `SESSION_SAVE_EVERY_REQUEST = True` in `config/settings.py`. As an extra limit, `AbsoluteSessionTimeoutMiddleware` in `portal/middleware.py` ends any session 8 hours after login. | `test_idle_session_expires_after_15_minutes`, `test_session_still_valid_just_before_15_minutes` |
| R5 | After logout, a request that reuses the old session cookie shall be redirected to the login page. | `LogoutView` in `portal/urls.py` accepts only POST with a CSRF token and calls `logout()`, which deletes the server-side session row. | `test_old_cookie_rejected_after_logout`, `test_replayed_cookie_cannot_reach_protected_pages` |
| R6 | A request by a student for a submission they do not own (view, edit, or delete) shall return 404, the same response as for a submission ID that does not exist. | `get_own_submission()` in `portal/access.py` looks up the submission with `student=request.user`, the user taken from the session. Anonymous visitors never reach it: `LoginRequiredMiddleware` sends them to the login page from every page except home and login. | `test_cannot_view_others`, `test_cannot_edit_others`, `test_missing_and_foreign_ids_look_the_same` |
| R7 | A request to any instructor page (grade submissions, create assignments, lock or unlock students) by a user who is not in the Admin group shall return 403. | The `instructor_required` decorator in `portal/views.py` checks the session user's group and raises `PermissionDenied` (403). | `test_every_instructor_page_forbids_get`, `test_every_instructor_page_forbids_post` |
| R8 | A grade value sent by a student in a submission form shall be ignored and shall not change the stored grade. | The student `SubmissionForm` in `portal/forms.py` only accepts the `text` field, so a posted `grade` is discarded. Only the instructor grading form can set a grade. | `test_grade_field_ignored_on_new_submission`, `test_grade_field_ignored_on_edit` |

Run all tests with `python manage.py test portal`.

# Running the application

See `README.md` in the repository. The app runs at <http://localhost:8000> with `docker compose up --build`, or with a Python 3.12+ venv on Windows, macOS, or Linux. Seeded accounts: `user1` / `password1` and `user2` / `password2` (students), `admin` / `adminpassword` (instructor).

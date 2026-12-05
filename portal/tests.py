from datetime import timedelta
from pathlib import Path
import time_machine
from django.test import Client, TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import identify_hasher
from django.contrib.sessions.models import Session
from django.urls import NoReverseMatch, URLResolver, get_resolver, reverse
from django.utils import timezone

from portal.models import LoginAttempt, Assignment, Submission

User = get_user_model()

# Create your tests here.

class PasswordHashingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="testuser", password="testpass")
        cls.password = "testpass"

    def test_password_stored_with_argon2(self):
        self.assertTrue(self.user.password.startswith("argon2$"))

    def test_hasher_is_argon2(self):
        hasher = identify_hasher(self.user.password)
        self.assertEqual(hasher.algorithm, "argon2")

    def test_password_not_stored_in_plain_text(self):
        self.assertNotEqual(self.user.password, self.password)

class LoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="testuser", password="testpass")
        cls.password = "testpass"
        cls.otheruser = User.objects.create_user(username="otheruser", password="otherpass")
        cls.otherpassword = "otherpass"

    def login(self, username, password):
        return self.client.post(reverse("login"), {"username": username, "password": password})

    def test_successful_login_redirects_home(self):
        response = self.login("testuser", "testpass")
        self.assertRedirects(response, reverse("home"))

    def test_successful_login_authenticates_user(self):
        response = self.login("testuser", "testpass")
        self.assertEqual(response.wsgi_request.user, self.user)

    def test_wrong_password_rejected(self):
        response = self.login("testuser", "wrongpass")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_wrong_password_and_unknown_user_look_identical(self):
        response1 = self.login("testuser", "wrongpass")
        response2 = self.login("unknownuser", "testpass")
        self.assertEqual(response1.status_code, response2.status_code)
        self.assertEqual(list(response1.context["form"].non_field_errors()), list(response2.context["form"].non_field_errors()))

    def test_empty_fields_do_not_create_attempt(self):
        response = self.login("", "")
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertEqual(LoginAttempt.objects.count(), 0)
        self.assertEqual(response.status_code, 200)

    def test_very_long_username_handled(self):
        long_username = "x" * 10000
        response = self.login(long_username, "testpass")
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertEqual(response.status_code, 200)

    def test_session_key_changes_on_login(self):
        self.client.get(reverse("login"))
        session = self.client.session
        session["pre_login_key"] = "initial_value"
        session.save()

        old_session_key = self.client.session.session_key
        self.assertIsNotNone(old_session_key)

        response = self.login(self.user.username, self.password)
        self.assertEqual(response.status_code, 302)

        new_session_key = self.client.session.session_key
        self.assertIsNotNone(new_session_key)
        self.assertNotEqual(old_session_key, new_session_key)

    def test_open_redirect_blocked(self):
        response = self.client.post(reverse("login"), {"username": "testuser", "password": "testpass", "next": "https://evil.com/"})
        self.assertRedirects(response, reverse("home"))

    def test_login_requires_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(reverse("login"), {"username": "testuser", "password": "testpass"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

class LockoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="testuser", password="testpass")
        cls.password = "testpass"
        cls.otheruser = User.objects.create_user(username="otheruser", password="otherpass")
        cls.otherpassword = "otherpass"

    def login(self, username, password):
        return self.client.post(reverse("login"), {"username": username, "password": password})

    def fail_login(self, username, times):
        for _ in range(times):
            self.login(username, "wrongpass")

    def test_four_failures_then_correct_password_works(self):
        self.fail_login("testuser", 4)
        response = self.login("testuser", "testpass")
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_five_failures_rejects_correct_password(self):
        self.fail_login("testuser", 5)
        response = self.login("testuser", "testpass")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_five_failures_sets_lock_for_15_minutes(self):
        self.fail_login("testuser", 5)
        attempt = LoginAttempt.objects.get(username="testuser")
        expected = timezone.now() + timedelta(minutes=15)
        self.assertAlmostEqual(attempt.locked_until, expected, delta=timedelta(seconds=10))

    def test_locked_error_matches_wrong_password_error(self):
        wrong = self.login("otheruser", "wrongpass")
        self.fail_login("testuser", 5)
        locked = self.login("testuser", "testpass")
        self.assertEqual(wrong.status_code, locked.status_code)
        self.assertEqual(list(wrong.context["form"].non_field_errors()), list(locked.context["form"].non_field_errors()))

    def test_lock_does_not_affect_other_user(self):
        self.fail_login("testuser", 5)
        response = self.login("otheruser", "otherpass")
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_unknown_username_also_locks(self):
        self.fail_login("ghostuser", 5)
        attempt = LoginAttempt.objects.get(username="ghostuser")
        self.assertIsNotNone(attempt.locked_until)

    def test_success_resets_counter(self):
        self.fail_login("testuser", 4)
        self.login("testuser", "testpass")
        self.client.logout()
        self.fail_login("testuser", 4)
        response = self.login("testuser", "testpass")
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_lock_expires_after_15_minutes(self):
        with time_machine.travel(timezone.now(), tick=False) as traveller:
            self.fail_login("testuser", 5)
            traveller.shift(timedelta(minutes=15, seconds=1))
            response = self.login("testuser", "testpass")
            self.assertTrue(response.wsgi_request.user.is_authenticated)
            self.assertFalse(LoginAttempt.objects.filter(username="testuser").exists())

    def test_still_locked_just_before_15_minutes(self):
        with time_machine.travel(timezone.now(), tick=False) as traveller:
            self.fail_login("testuser", 5)
            traveller.shift(timedelta(minutes=14, seconds=59))
            response = self.login("testuser", "testpass")
            self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_uppercase_username_does_not_bypass_lock(self):
        self.fail_login("testuser", 5)
        response = self.login("TESTUSER", "testpass")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

class LogoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="testuser", password="testpass")
        cls.password = "testpass"

    def setUp(self):
        self.client.login(username="testuser", password="testpass")
        self.session_key = self.client.session.session_key

    def test_get_logout_not_allowed(self):
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Session.objects.filter(session_key=self.session_key).exists())
        home = self.client.get(reverse("home"))
        self.assertTrue(home.wsgi_request.user.is_authenticated)

    def test_logout_requires_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.cookies["sessionid"] = self.session_key
        response = csrf_client.post(reverse("logout"))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Session.objects.filter(session_key=self.session_key).exists())

    def test_post_logout_redirects_to_login(self):
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))

    def test_post_logout_deletes_session(self):
        self.client.post(reverse("logout"))
        self.assertFalse(Session.objects.filter(session_key=self.session_key).exists())

    def test_old_cookie_rejected_after_logout(self):
        self.client.post(reverse("logout"))
        replay_client = Client()
        replay_client.cookies["sessionid"] = self.session_key
        response = replay_client.get(reverse("home"))
        self.assertFalse(response.wsgi_request.user.is_authenticated)

class SessionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="testuser", password="testpass")
        cls.password = "testpass"

    def login(self, username, password):
        return self.client.post(reverse("login"), {"username": username, "password": password})

    def is_logged_in(self):
        response = self.client.get(reverse("home"))
        return response.wsgi_request.user.is_authenticated

    def test_session_cookie_is_httponly(self):
        response = self.login("testuser", "testpass")
        self.assertTrue(response.cookies["sessionid"]["httponly"])

    def test_session_cookie_is_samesite_strict(self):
        response = self.login("testuser", "testpass")
        self.assertEqual(response.cookies["sessionid"]["samesite"], "Strict")

    def test_session_cookie_max_age_is_15_minutes(self):
        response = self.login("testuser", "testpass")
        self.assertEqual(int(response.cookies["sessionid"]["max-age"]), 900)

    def test_session_expiry_slides_with_activity(self):
        with time_machine.travel(timezone.now(), tick=False) as traveller:
            self.login("testuser", "testpass")
            session_key = self.client.session.session_key
            old_expiry = Session.objects.get(session_key=session_key).expire_date
            traveller.shift(timedelta(minutes=5))
            self.client.get(reverse("home"))
            new_expiry = Session.objects.get(session_key=session_key).expire_date
            self.assertGreater(new_expiry, old_expiry)

    def test_idle_session_expires_after_15_minutes(self):
        with time_machine.travel(timezone.now(), tick=False) as traveller:
            self.login("testuser", "testpass")
            traveller.shift(timedelta(minutes=15, seconds=1))
            self.assertFalse(self.is_logged_in())

    def test_session_still_valid_just_before_15_minutes(self):
        with time_machine.travel(timezone.now(), tick=False) as traveller:
            self.login("testuser", "testpass")
            traveller.shift(timedelta(minutes=14, seconds=59))
            self.assertTrue(self.is_logged_in())

    def test_active_session_expires_after_8_hours(self):
        with time_machine.travel(timezone.now(), tick=False) as traveller:
            self.login("testuser", "testpass")
            session_key = self.client.session.session_key
            # Stay active every 10 minutes so the idle timeout never triggers
            for _ in range(48):
                traveller.shift(timedelta(minutes=10))
                self.client.get(reverse("home"))
            traveller.shift(timedelta(minutes=1))
            self.assertFalse(self.is_logged_in())
            self.assertFalse(Session.objects.filter(session_key=session_key).exists())

    def test_active_session_still_valid_before_8_hours(self):
        with time_machine.travel(timezone.now(), tick=False) as traveller:
            self.login("testuser", "testpass")
            # 47 x 10 minutes = 7h50m, then 9 more minutes = 7h59m
            for _ in range(47):
                traveller.shift(timedelta(minutes=10))
                self.client.get(reverse("home"))
            traveller.shift(timedelta(minutes=9))
            self.assertTrue(self.is_logged_in())

def all_url_names(patterns=None):
    if patterns is None:
        patterns = get_resolver().url_patterns
    names = []
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            names += all_url_names(pattern.url_patterns)
        elif pattern.name:
            names.append(pattern.name)
    return names

class LoginRequiredTests(TestCase):
    PUBLIC_PAGES = {"home", "login", "logout"}

    def test_url_walk_finds_pages(self):
        self.assertIn("home", all_url_names())

    def test_public_pages_load_for_anonymous_user(self):
        for name in ["home", "login"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)

    def test_every_other_page_redirects_to_login(self):
        for name in all_url_names():
            if name in self.PUBLIC_PAGES:
                continue
            try:
                url = reverse(name)
            except NoReverseMatch:
                continue  # needs URL arguments; test these pages individually
            with self.subTest(page=name):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))

class ConfigTests(TestCase):
    def test_admin_panel_removed(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 404)

class StudentAccessTests(TestCase):
    def setUp(self):
        self.u1 = User.objects.create_user("t1", password="123456")
        self.u2 = User.objects.create_user("t2", password="123456")
        a = Assignment.objects.create(title="A1", due_date=timezone.now() + timedelta(days=7))
        self.s2 = Submission.objects.create(assignment=a, student=self.u2, text="u2 work")
        self.client.force_login(self.u1)

    def test_cannot_view_others(self):
        self.assertEqual(self.client.get(f"/submissions/{self.s2.pk}/").status_code, 404)

    def test_cannot_edit_others(self):
        r = self.client.post(f"/submissions/{self.s2.pk}/edit/", {"text": "hacked"})
        self.assertEqual(r.status_code, 404)
        self.s2.refresh_from_db()
        self.assertEqual(self.s2.text, "u2 work")

    def test_cannot_delete_others(self):
        self.client.post(f"/submissions/{self.s2.pk}/delete/")
        self.assertTrue(Submission.objects.filter(pk=self.s2.pk).exists())

    def test_delete_rejects_get(self):
        self.client.force_login(self.u2)
        r = self.client.get(f"/submissions/{self.s2.pk}/delete/")
        self.assertEqual(r.status_code, 405)

    def test_student_cannot_set_grade(self):
        self.client.force_login(self.u2)
        self.client.post(f"/submissions/{self.s2.pk}/edit/", {"text": "new", "grade": 100})
        self.s2.refresh_from_db()
        self.assertIsNone(self.s2.grade)



class SecurityHeaderTests(TestCase):
    """Issue #5: every response carries the security headers."""

    def setUp(self):
        self.response = self.client.get(reverse("login"))

    def test_csp_header_present(self):
        csp = self.response["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertIn("object-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)

    def test_csp_does_not_allow_inline_scripts(self):
        self.assertNotIn("unsafe-inline", self.response["Content-Security-Policy"])
        self.assertNotIn("unsafe-eval", self.response["Content-Security-Policy"])

    def test_x_frame_options_deny(self):
        self.assertEqual(self.response["X-Frame-Options"], "DENY")

    def test_nosniff(self):
        self.assertEqual(self.response["X-Content-Type-Options"], "nosniff")

    def test_referrer_policy(self):
        self.assertEqual(self.response["Referrer-Policy"], "same-origin")

    def test_headers_on_public_home_page_too(self):
        response = self.client.get(reverse("home"))
        self.assertIn("Content-Security-Policy", response)
        self.assertEqual(response["X-Frame-Options"], "DENY")


class TemplateSafetyTests(TestCase):
    """Issue #5: no form without a CSRF token, no |safe, no csrf_exempt or mark_safe."""

    PORTAL_DIR = Path(__file__).resolve().parent

    def _files(self, pattern):
        return [p for p in self.PORTAL_DIR.rglob(pattern) if "migrations" not in p.parts]

    def test_every_post_form_has_csrf_token(self):
        import re
        for path in self._files("*.html"):
            text = path.read_text()
            forms = re.findall(r"<form\b[^>]*>.*?</form>", text, re.S | re.I)
            for form in forms:
                if re.search(r'method\s*=\s*["\']?post', form, re.I):
                    self.assertIn("{% csrf_token %}", form, f"form without csrf_token in {path.name}")

    def test_no_safe_filter_in_templates(self):
        import re
        for path in self._files("*.html"):
            code = re.sub(r"\{#.*?#\}", "", path.read_text())  # ignore template comments
            self.assertNotRegex(code, r"\|\s*safe\b", f"|safe used in {path.name}")
            self.assertNotIn("{% autoescape off", code, f"autoescape off in {path.name}")

    def test_no_csrf_exempt_or_mark_safe_in_code(self):
        this_file = Path(__file__).resolve()
        for path in self._files("*.py"):
            if path == this_file:
                continue
            text = path.read_text()
            self.assertNotIn("csrf_exempt", text, f"csrf_exempt used in {path.name}")
            self.assertNotIn("mark_safe", text, f"mark_safe used in {path.name}")

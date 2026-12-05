from datetime import timedelta
from pathlib import Path
import time_machine
from django.test import Client, TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.hashers import identify_hasher
from django.contrib.sessions.models import Session
from django.urls import URLResolver, get_resolver, reverse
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

def all_url_patterns(patterns=None):
    """Every named URL pattern in the project, including ones in included URLconfs."""
    if patterns is None:
        patterns = get_resolver().url_patterns
    found = []
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            found += all_url_patterns(pattern.url_patterns)
        elif pattern.name:
            found.append(pattern)
    return found


def all_url_names(patterns=None):
    return [p.name for p in all_url_patterns(patterns)]


def url_for(pattern, values=None):
    """Reverse a pattern, filling each URL argument from values (default 1)."""
    values = values or {}
    kwargs = {name: values.get(name, 1) for name in pattern.pattern.converters}
    return reverse(pattern.name, kwargs=kwargs)


class LoginRequiredTests(TestCase):
    """Issue #6: logged-out visitors are sent to the login page from every protected page."""

    PUBLIC_PAGES = {"home", "login", "logout"}

    def test_url_walk_finds_pages(self):
        names = all_url_names()
        self.assertIn("home", names)
        # Pages with URL arguments are part of the walk too
        self.assertIn("submission_detail", names)
        self.assertIn("instructor_toggle_student", names)

    def test_public_pages_load_for_anonymous_user(self):
        for name in ["home", "login"]:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)

    def assert_sent_to_login(self, response, url):
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"{reverse('login')}?next={url}")

    def test_every_protected_page_redirects_get_to_login(self):
        for pattern in all_url_patterns():
            if pattern.name in self.PUBLIC_PAGES:
                continue
            url = url_for(pattern)
            with self.subTest(page=pattern.name, method="GET"):
                self.assert_sent_to_login(self.client.get(url), url)

    def test_every_protected_page_redirects_post_to_login(self):
        for pattern in all_url_patterns():
            if pattern.name in self.PUBLIC_PAGES:
                continue
            url = url_for(pattern)
            with self.subTest(page=pattern.name, method="POST"):
                self.assert_sent_to_login(self.client.post(url, {"text": "x", "grade": 100}), url)

    def test_anonymous_post_changes_nothing(self):
        student = User.objects.create_user("victim", password="pw-victim-123")
        assignment = Assignment.objects.create(title="A1", due_date=timezone.now() + timedelta(days=7))
        sub = Submission.objects.create(assignment=assignment, student=student, text="original")
        self.client.post(reverse("submission_edit", args=[sub.pk]), {"text": "hacked"})
        self.client.post(reverse("submission_delete", args=[sub.pk]))
        self.client.post(reverse("instructor_grade_submission", args=[sub.pk]), {"grade": 100})
        self.client.post(reverse("instructor_toggle_student", args=[student.pk]))
        sub.refresh_from_db()
        student.refresh_from_db()
        self.assertEqual(sub.text, "original")
        self.assertIsNone(sub.grade)
        self.assertTrue(student.is_active)


class ConfigTests(TestCase):
    def test_admin_panel_removed(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 404)


class PortalUsersMixin:
    """Two students in the User group and one instructor in the Admin group, like seed_users."""

    @classmethod
    def setUpTestData(cls):
        student_group = Group.objects.create(name="User")
        admin_group = Group.objects.create(name="Admin")
        cls.user1 = User.objects.create_user("user1", password="password1")
        cls.user2 = User.objects.create_user("user2", password="password2")
        cls.user1.groups.add(student_group)
        cls.user2.groups.add(student_group)
        cls.instructor = User.objects.create_user("admin", password="adminpassword", is_staff=True)
        cls.instructor.groups.add(admin_group)
        cls.assignment = Assignment.objects.create(title="A1", due_date=timezone.now() + timedelta(days=7))
        cls.other_assignment = Assignment.objects.create(title="A2", due_date=timezone.now() + timedelta(days=14))
        cls.sub2 = Submission.objects.create(assignment=cls.assignment, student=cls.user2, text="user2 work")


class OtherStudentsSubmissionTests(PortalUsersMixin, TestCase):
    """Issue #6: user1 can't view, edit, or delete user2's submission."""

    def setUp(self):
        self.client.force_login(self.user1)

    def assert_untouched(self):
        self.sub2.refresh_from_db()
        self.assertEqual(self.sub2.text, "user2 work")
        self.assertIsNone(self.sub2.grade)
        self.assertEqual(self.sub2.student, self.user2)

    def test_cannot_view_others(self):
        response = self.client.get(reverse("submission_detail", args=[self.sub2.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, "user2 work", status_code=404)

    def test_cannot_open_edit_page_of_others(self):
        response = self.client.get(reverse("submission_edit", args=[self.sub2.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, "user2 work", status_code=404)

    def test_cannot_edit_others(self):
        response = self.client.post(reverse("submission_edit", args=[self.sub2.pk]), {"text": "hacked"})
        self.assertEqual(response.status_code, 404)
        self.assert_untouched()

    def test_cannot_delete_others(self):
        response = self.client.post(reverse("submission_delete", args=[self.sub2.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Submission.objects.filter(pk=self.sub2.pk).exists())

    def test_missing_and_foreign_ids_look_the_same(self):
        # A 404 for both, so user1 can't probe which submission ids exist
        foreign = self.client.get(reverse("submission_detail", args=[self.sub2.pk]))
        missing = self.client.get(reverse("submission_detail", args=[999999]))
        self.assertEqual(foreign.status_code, missing.status_code)

    def test_delete_rejects_get(self):
        self.client.force_login(self.user2)
        response = self.client.get(reverse("submission_delete", args=[self.sub2.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Submission.objects.filter(pk=self.sub2.pk).exists())

    def test_owner_can_edit_own(self):
        # Control: the 404s above come from the ownership check, not a broken view
        self.client.force_login(self.user2)
        response = self.client.post(reverse("submission_edit", args=[self.sub2.pk]), {"text": "updated"})
        self.assertRedirects(response, reverse("submission_detail", args=[self.sub2.pk]), fetch_redirect_response=False)
        self.sub2.refresh_from_db()
        self.assertEqual(self.sub2.text, "updated")

    def test_owner_can_delete_own(self):
        self.client.force_login(self.user2)
        self.client.post(reverse("submission_delete", args=[self.sub2.pk]))
        self.assertFalse(Submission.objects.filter(pk=self.sub2.pk).exists())


class StudentGradeTests(PortalUsersMixin, TestCase):
    """Issue #6: a student can't set their own grade, even by adding a grade field to the request."""

    def test_grade_field_ignored_on_edit(self):
        self.client.force_login(self.user2)
        self.client.post(reverse("submission_edit", args=[self.sub2.pk]), {"text": "new", "grade": 100})
        self.sub2.refresh_from_db()
        self.assertEqual(self.sub2.text, "new")
        self.assertIsNone(self.sub2.grade)

    def test_grade_field_does_not_overwrite_existing_grade(self):
        Submission.objects.filter(pk=self.sub2.pk).update(grade=40)
        self.client.force_login(self.user2)
        self.client.post(reverse("submission_edit", args=[self.sub2.pk]), {"text": "new", "grade": 100})
        self.sub2.refresh_from_db()
        self.assertEqual(self.sub2.grade, 40)

    def test_grade_field_ignored_on_new_submission(self):
        self.client.force_login(self.user1)
        response = self.client.post(
            reverse("submit", args=[self.other_assignment.pk]),
            {"text": "my work", "grade": 100},
        )
        sub = Submission.objects.get(student=self.user1, assignment=self.other_assignment)
        self.assertRedirects(response, reverse("submission_detail", args=[sub.pk]), fetch_redirect_response=False)
        self.assertIsNone(sub.grade)

    def test_other_model_fields_ignored_on_new_submission(self):
        # Mass assignment: student, assignment and submission_time can't be set from the request either
        self.client.force_login(self.user1)
        self.client.post(
            reverse("submit", args=[self.other_assignment.pk]),
            {"text": "my work", "student": self.user2.pk, "assignment": self.assignment.pk,
             "submission_time": "2000-01-01T00:00"},
        )
        sub = Submission.objects.get(text="my work")
        self.assertEqual(sub.student, self.user1)
        self.assertEqual(sub.assignment, self.other_assignment)
        self.assertGreater(sub.submission_time, timezone.now() - timedelta(minutes=1))

    def test_student_cannot_use_instructor_grade_page(self):
        self.client.force_login(self.user2)
        response = self.client.post(reverse("instructor_grade_submission", args=[self.sub2.pk]), {"grade": 100})
        self.assertEqual(response.status_code, 403)
        self.sub2.refresh_from_db()
        self.assertIsNone(self.sub2.grade)


class StudentInstructorPageTests(PortalUsersMixin, TestCase):
    """Issue #6: a student can't open or submit to any instructor page."""

    def setUp(self):
        self.client.force_login(self.user1)
        self.url_values = {"pk": self.sub2.pk, "user_id": self.user2.pk}

    def instructor_patterns(self):
        patterns = [p for p in all_url_patterns() if p.name.startswith("instructor_")]
        self.assertGreaterEqual(len(patterns), 5)
        return patterns

    def test_every_instructor_page_forbids_get(self):
        for pattern in self.instructor_patterns():
            with self.subTest(page=pattern.name):
                response = self.client.get(url_for(pattern, self.url_values))
                self.assertIn(response.status_code, (403, 405))

    def test_every_instructor_page_forbids_post(self):
        for pattern in self.instructor_patterns():
            with self.subTest(page=pattern.name):
                response = self.client.post(url_for(pattern, self.url_values), {"grade": 100})
                self.assertEqual(response.status_code, 403)

    def test_cannot_create_assignment(self):
        count = Assignment.objects.count()
        self.client.post(reverse("instructor_create_assignment"), {
            "title": "Free A", "description": "x", "due_date": "2030-01-01T12:00",
        })
        self.assertEqual(Assignment.objects.count(), count)

    def test_cannot_lock_another_student(self):
        self.client.post(reverse("instructor_toggle_student", args=[self.user2.pk]))
        self.user2.refresh_from_db()
        self.assertTrue(self.user2.is_active)

    def test_cannot_see_other_students_work_on_dashboard(self):
        response = self.client.get(reverse("instructor_dashboard"))
        self.assertNotContains(response, "user2 work", status_code=403)

    def test_student_without_any_group_is_also_forbidden(self):
        loner = User.objects.create_user("loner", password="pw-loner-123")
        self.client.force_login(loner)
        self.assertEqual(self.client.get(reverse("instructor_dashboard")).status_code, 403)

    def test_instructor_can_open_dashboard(self):
        # Control: the 403s above come from the role check, not a broken page
        self.client.force_login(self.instructor)
        self.assertEqual(self.client.get(reverse("instructor_dashboard")).status_code, 200)


class SessionAfterLogoutTests(PortalUsersMixin, TestCase):
    """Issue #6: the session stops working after logout."""

    def setUp(self):
        self.client.post(reverse("login"), {"username": "user1", "password": "password1"})
        self.session_key = self.client.session.session_key
        self.protected = reverse("submission_edit", args=[self.sub2.pk])

    def test_logged_in_before_logout(self):
        self.assertTrue(Session.objects.filter(session_key=self.session_key).exists())
        response = self.client.get(self.protected)
        self.assertEqual(response.status_code, 404)  # reaches the view, which hides user2's work

    def test_same_browser_sent_to_login_after_logout(self):
        self.client.post(reverse("logout"))
        response = self.client.get(self.protected)
        self.assertRedirects(response, f"{reverse('login')}?next={self.protected}", fetch_redirect_response=False)

    def test_replayed_cookie_cannot_reach_protected_pages(self):
        self.client.post(reverse("logout"))
        replay = Client()
        replay.cookies["sessionid"] = self.session_key
        for url in [reverse("assignment_list"), reverse("instructor_dashboard"), self.protected]:
            with self.subTest(url=url):
                response = replay.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))

    def test_replayed_cookie_cannot_post(self):
        Submission.objects.create(assignment=self.other_assignment, student=self.user1, text="mine")
        mine = Submission.objects.get(student=self.user1)
        self.client.post(reverse("logout"))
        replay = Client()
        replay.cookies["sessionid"] = self.session_key
        replay.post(reverse("submission_edit", args=[mine.pk]), {"text": "changed"})
        replay.post(reverse("submission_delete", args=[mine.pk]))
        mine.refresh_from_db()
        self.assertEqual(mine.text, "mine")


class LockoutAcrossClientsTests(PortalUsersMixin, TestCase):
    """Issue #6: the account locks after 5 wrong passwords, whatever browser or session tries."""

    def attempt(self, password, client=None):
        client = client or Client()  # fresh cookies each time, like a script or a new browser
        return client.post(reverse("login"), {"username": "user1", "password": password})

    def test_five_wrong_passwords_from_different_clients_lock(self):
        for _ in range(5):
            self.attempt("wrong")
        response = self.attempt("password1")
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertNotIn("sessionid", response.cookies)

    def test_lock_holds_for_more_correct_attempts(self):
        for _ in range(5):
            self.attempt("wrong")
        for _ in range(3):
            self.assertFalse(self.attempt("password1").wsgi_request.user.is_authenticated)

    def test_four_wrong_passwords_do_not_lock(self):
        for _ in range(4):
            self.attempt("wrong")
        self.assertTrue(self.attempt("password1").wsgi_request.user.is_authenticated)

    def test_locked_user_cannot_reach_protected_page(self):
        for _ in range(5):
            self.attempt("wrong")
        client = Client()
        self.attempt("password1", client)
        response = client.get(reverse("assignment_list"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))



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


class StudentPagesTests(PortalUsersMixin, TestCase):
    """Issue #7: a student can use every student page on their own work."""

    def setUp(self):
        self.client.force_login(self.user1)

    def test_student_pages_load(self):
        for name in ["home", "dashboard", "assignment_list"]:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.assertEqual(self.client.get(reverse("submit", args=[self.assignment.pk])).status_code, 200)

    def test_submit_view_edit_delete_own_work(self):
        response = self.client.post(reverse("submit", args=[self.assignment.pk]), {"text": "my answer"})
        sub = Submission.objects.get(student=self.user1, assignment=self.assignment)
        self.assertRedirects(response, reverse("submission_detail", args=[sub.pk]))

        detail = self.client.get(reverse("submission_detail", args=[sub.pk]))
        self.assertContains(detail, "my answer")
        self.assertContains(detail, "Not graded yet")
        self.assertEqual(self.client.get(reverse("submission_edit", args=[sub.pk])).status_code, 200)

        self.client.post(reverse("submission_edit", args=[sub.pk]), {"text": "better answer"})
        sub.refresh_from_db()
        self.assertEqual(sub.text, "better answer")
        self.assertContains(self.client.get(reverse("dashboard")), "A1")

        response = self.client.post(reverse("submission_delete", args=[sub.pk]))
        self.assertRedirects(response, reverse("dashboard"))
        self.assertFalse(Submission.objects.filter(pk=sub.pk).exists())

    def test_dashboard_lists_only_own_work(self):
        Submission.objects.create(assignment=self.other_assignment, student=self.user1, text="mine")
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "A2")
        self.assertNotContains(response, "A1")  # user2's submission is for A1

    def test_home_links_match_role(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("assignment_list"))
        self.assertNotContains(response, reverse("instructor_dashboard"))
        self.client.force_login(self.instructor)
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("instructor_dashboard"))
        self.assertNotContains(response, f'href="{reverse("assignment_list")}"')


class SeedCommandTests(TestCase):
    def test_seed_creates_accounts_and_one_assignment(self):
        from django.core.management import call_command
        from io import StringIO
        call_command("seed_users", stdout=StringIO())
        call_command("seed_users", stdout=StringIO())  # safe to run twice
        self.assertEqual(Assignment.objects.count(), 1)
        self.assertTrue(User.objects.get(username="admin").groups.filter(name="Admin").exists())
        self.assertTrue(User.objects.get(username="user1").check_password("password1"))

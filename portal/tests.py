from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from .models import Assignment, Submission

User = get_user_model()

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

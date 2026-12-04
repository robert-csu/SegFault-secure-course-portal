from django.db import models
from django.conf import settings
from django.core.validators import MaxValueValidator

# Create your models here.
class Assignment(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    due_date = models.DateTimeField()

    def __str__(self):
        return self.title

class Submission(models.Model):
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'student'], name='one_submission_per_student')
        ]
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    text = models.TextField()
    submission_time = models.DateTimeField(auto_now_add=True)
    grade = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MaxValueValidator(100)])

    def __str__(self):
        return f"{self.assignment.title} - {self.student.username}"

class LoginAttempt(models.Model):
    username = models.CharField(max_length=150, unique=True)
    failed_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
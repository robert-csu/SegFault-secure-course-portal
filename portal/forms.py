from datetime import timedelta
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction
from django.utils import timezone
from .models import LoginAttempt, Submission


class CustomAuthenticationForm(AuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username")
        if username:
            now = timezone.now()
            attempt = LoginAttempt.objects.filter(username=username).first()
            if attempt and attempt.locked_until and attempt.locked_until > now:
                raise self.get_invalid_login_error()
            try:
                cleaned_data = super().clean()
            except forms.ValidationError:
                with transaction.atomic():
                    attempt, _ = LoginAttempt.objects.get_or_create(username=username)
                    attempt = LoginAttempt.objects.select_for_update().get(username=username)
                    attempt.failed_count += 1
                    if attempt.failed_count >= 5:
                        attempt.locked_until = now + timedelta(minutes=15)
                        attempt.failed_count = 0
                    attempt.save()
                raise
            if attempt:
                attempt.delete()
            return cleaned_data

        return super().clean()

class SubmissionForm(forms.ModelForm):
    class Meta:
        model = Submission
        fields = ["text"]
        widgets = {"text": forms.Textarea(attrs={"maxlength": 1000})}

    def clean_text(self):
        text = self.cleaned_data["text"].strip()
        if not text:
            raise forms.ValidationError("Submission can't be empty")
        if len(text) > 1000:
            raise forms.ValidationError("Submission is too long")

        return text

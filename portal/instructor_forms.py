from django import forms
from .models import Submission, Assignment


class GradeSubmissionForm(forms.ModelForm):
    class Meta:
        model = Submission
        fields = ["grade"]
        widgets = {
            "grade": forms.NumberInput(attrs={
                "min": 0,
                "max": 100,
                "placeholder": "Enter grade (0-100)"
            })
        }


class AssignmentForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ["title", "description", "due_date"]
        widgets = {
            "due_date": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M"
            )
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["due_date"].input_formats = ["%Y-%m-%dT%H:%M"]  

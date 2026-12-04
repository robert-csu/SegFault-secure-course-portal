from django import forms
from .models import Submission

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

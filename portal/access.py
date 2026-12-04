from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from .models import Submission

def _require_student(user):
	if user.is_staff:
		raise PermissionDenied

def get_own_submission(request, submission_id):
	_require_student(request.student)
	return get_object_or_404(Submission, pk=submission_id, student=request.user)

def own_submissions(request):
	_require_student(request.student)
	return Submission.objects.filter(student=request.user).select_related("assignment")

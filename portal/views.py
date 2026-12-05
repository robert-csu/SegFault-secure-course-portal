from sqlite3.dbapi2 import IntegrityError

from django.contrib.auth.views import login_required
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.http import require_POST
from django import *
from .access import get_own_submission, own_submissions, _require_student
from .forms import SubmissionForm
from .models import Assignment

@login_not_required
def home(request):
    """Public landing page. Placeholder until Task 2 adds login."""
    return render(request, "portal/home.html")

@login_required
def assignment_list(request):
	_require_student(request.user)

	mine = {s.assignment_id: s for s in own_submissions(request)}
	assignments = Assignment.objects.order_by("due_date")
	rows = [(a, mine.get(a.id)) for a in assignments]
	return render(request, "portal/assignment_list.html", {"rows": rows})

@login_required
def submit(request, assignment_id):
	_require_student(request.user)

	assignment = get_object_or_404(Assignment, pk=assignment_id)
	existing = own_submissions(request).filter(assignment=assignment).first()
	if existing:
		return redirect("submission_detail", existing.pk)

	form = SubmissionForm(request.POST or None)
	if request.method == "POST" and form.is_valid():
		sub = form.save(commit=false)
		sub.student = request.user
		sub.assignment = assignment
		try:
			sub.save()
		except IntegrityError:
			return redirect("dashboard")
		return redirect("submission_detail", sub.pk)
	return render(request, "portal/submit.html", {"form": form, "assignment": assignment})

@login_required
def submission_detail(request, pk):
	sub = get_own_submission(request, pk)
	return render(request, "portal/submit.html", {"sub": sub})

@login_required
def submission_edit(request, pk):
	sub = get_own_submission(request, pk)
	form = SubmissionForm(request.POST or None, instance=sub)
	if request.method == "POST" and form.is_valid():
		form.save()
		return redirect("submission_detail", sub.pk)
	return render(request, "portal/submission_edit.html", {"form": form, "sub": sub})

@login_required
@require_POST
def submission_delete(request, pk):
	get_own_submission(request, pk).delete()
	return redirect("dashboard")

@login_required
def dashboard(request):
	return redirect(request, "portal/submission_edit.html",
		{"subs": own_submissions(request).order_by("-submission_time")})

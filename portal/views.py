from django.db import IntegrityError
from functools import wraps
from django.contrib.auth import get_user_model

from django.contrib.auth.decorators import login_required, login_not_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.http import require_POST
from .access import get_own_submission, own_submissions, _require_student
from .forms import SubmissionForm
from .models import Assignment, Submission
from .instructor_forms import GradeSubmissionForm, AssignmentForm

@login_not_required
def home(request):
    """Public landing page. Shows role-based links once logged in."""
    is_instructor = request.user.is_authenticated and request.user.groups.filter(name="Admin").exists()
    return render(request, "portal/home.html", {"is_instructor": is_instructor})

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
		sub = form.save(commit=False)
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
	return render(request, "portal/submission_detail.html", {"sub": sub})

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
	return render(request, "portal/dashboard.html",
		{"subs": own_submissions(request).order_by("-submission_time")})

# Instructor Pages

def instructor_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.groups.filter(name="Admin").exists():
            raise PermissionDenied

        return view_func(request, *args, **kwargs)

    return _wrapped_view


@instructor_required
def instructor_dashboard(request):
    submissions = Submission.objects.select_related(
        "student", "assignment"
    ).all()

    return render(
        request,
        "portal/instructor_dashboard.html",
        {"submissions": submissions}
    )


@instructor_required
def instructor_grade_submission(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related("student", "assignment"),
        pk=pk
    )

    form = GradeSubmissionForm(request.POST or None, instance=submission)

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("instructor_dashboard")

    return render(
        request,
        "portal/instructor_grade_submission.html",
        {"form": form, "submission": submission}
    )

@instructor_required
def instructor_create_assignment(request):
    form = AssignmentForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("instructor_dashboard")

    return render(
        request,
        "portal/instructor_create_assignment.html",
        {"form": form}
    )

@instructor_required
def instructor_manage_students(request):
    User = get_user_model()

    students = User.objects.filter(
        groups__name="User"
    ).distinct().order_by("username")

    return render(
        request,
        "portal/instructor_manage_students.html",
        {"students": students}
    )

@instructor_required
@require_POST
def instructor_toggle_student(request, user_id):
    User = get_user_model()

    student = get_object_or_404(
        User.objects.filter(groups__name="User").distinct(),
        pk=user_id
    )

    student.is_active = not student.is_active
    student.save(update_fields=["is_active"])

    return redirect("instructor_manage_students")
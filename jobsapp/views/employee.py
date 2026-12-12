from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.generic import ListView, UpdateView

from accounts.forms import EmployeeProfileUpdateForm
from accounts.models import User
from jobsapp.decorators import user_is_employee
from jobsapp.models import Applicant, Favorite


@method_decorator(login_required(login_url=reverse_lazy("accounts:login")), name="dispatch")
@method_decorator(user_is_employee, name="dispatch")
class EmployeeMyJobsListView(ListView):
    model = Applicant
    template_name = "jobs/employee/my-applications.html"
    context_object_name = "applicants"
    paginate_by = 6

    def get_queryset(self):
        self.queryset = (
            self.model.objects.select_related("job__company")
            .filter(user_id=self.request.user.id)
            .order_by("-created_at")
        )
        if (
            "status" in self.request.GET
            and len(self.request.GET.get("status")) > 0
            and int(self.request.GET.get("status")) > 0
        ):
            self.queryset = self.queryset.filter(status=int(self.request.GET.get("status")))
        return self.queryset


class EditProfileView(UpdateView):
    """Backward-compatible alias; canonical implementation lives in accounts.views."""

    model = User
    form_class = EmployeeProfileUpdateForm
    context_object_name = "employee"
    template_name = "jobs/employee/edit-profile.html"
    success_url = reverse_lazy("accounts:employee-profile-update")

    @method_decorator(login_required(login_url=reverse_lazy("accounts:login")))
    @method_decorator(user_is_employee)
    def dispatch(self, request, *args, **kwargs):
        from accounts.views import CandidateProfileUpdateView

        self.__class__ = CandidateProfileUpdateView
        return CandidateProfileUpdateView.dispatch(self, request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        from accounts.views import CandidateProfileUpdateView

        return CandidateProfileUpdateView.get(self, request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        from accounts.views import CandidateProfileUpdateView

        return CandidateProfileUpdateView.post(self, request, *args, **kwargs)

    def get_object(self, queryset=None):
        return self.request.user


@method_decorator(login_required(login_url=reverse_lazy("accounts:login")), name="dispatch")
@method_decorator(user_is_employee, name="dispatch")
class FavoriteListView(ListView):
    model = Favorite
    template_name = "jobs/employee/favorites.html"
    context_object_name = "favorites"

    def get_queryset(self):
        return self.model.objects.select_related("job__company").filter(soft_deleted=False, user=self.request.user)

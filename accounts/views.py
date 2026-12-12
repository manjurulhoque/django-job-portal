from django.contrib import auth, messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    RedirectView,
    UpdateView,
)

from accounts.forms import *
from accounts.forms import (
    CandidateLanguageForm,
    CandidateProfileForm,
    CertificationForm,
    EducationForm,
    ProjectForm,
    WorkExperienceForm,
)
from accounts.models import (
    CandidateLanguage,
    CandidateProfile,
    Certification,
    Education,
    Project,
    User,
    WorkExperience,
)


class RegisterEmployeeView(CreateView):
    model = User
    form_class = EmployeeRegistrationForm
    template_name = "accounts/employee/register.html"
    success_url = "/"

    extra_context = {"title": "Register"}

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return HttpResponseRedirect(self.success_url)
        return super().dispatch(self.request, *args, **kwargs)

    def post(self, request, *args, **kwargs):

        form = self.form_class(data=request.POST)

        if form.is_valid():
            user = form.save(commit=False)
            password = form.cleaned_data.get("password1")
            user.set_password(password)
            user.save()
            return redirect("accounts:login")
        else:
            return render(request, "accounts/employee/register.html", {"form": form})


class RegisterEmployerView(CreateView):
    model = User
    form_class = EmployerRegistrationForm
    template_name = "accounts/employer/register.html"
    success_url = "/"

    extra_context = {"title": "Register"}

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return HttpResponseRedirect(self.success_url)
        return super().dispatch(self.request, *args, **kwargs)

    def post(self, request, *args, **kwargs):

        form = self.form_class(data=request.POST)

        if form.is_valid():
            user = form.save(commit=False)
            password = form.cleaned_data.get("password1")
            user.set_password(password)
            user.save()
            return redirect("accounts:login")
        else:
            return render(request, "accounts/employer/register.html", {"form": form})


class LoginView(FormView):
    """
    Provides the ability to login as a user with an email and password
    """

    success_url = "/"
    form_class = UserLoginForm
    template_name = "accounts/login.html"

    extra_context = {"title": "Login"}

    def dispatch(self, request, *args, **kwargs):
        if self.request.user.is_authenticated:
            return HttpResponseRedirect(self.get_success_url())
        return super().dispatch(self.request, *args, **kwargs)

    def get_success_url(self):
        if "next" in self.request.GET and self.request.GET["next"] != "":
            return self.request.GET["next"]
        else:
            return self.success_url

    def get_form_class(self):
        return self.form_class

    def form_valid(self, form):
        auth.login(self.request, form.get_user())
        return HttpResponseRedirect(self.get_success_url())

    def form_invalid(self, form):
        """If the form is invalid, render the invalid form."""
        return self.render_to_response(self.get_context_data(form=form))


def _get_employee_profile(user):
    profile, _ = CandidateProfile.objects.get_or_create(user=user)
    return profile


class CandidateProfileDetailView(DetailView):
    """Public (or owner/employer-of-record) view of a candidate profile."""

    model = CandidateProfile
    template_name = "jobs/employee/profile-detail.html"
    context_object_name = "candidate_profile"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return CandidateProfile.objects.select_related("user", "preferred_category", "primary_resume").prefetch_related(
            "tags",
            "experiences",
            "education_entries",
            "projects",
            "certifications",
            "languages",
        )

    def get_object(self, queryset=None):
        obj = super().get_object(queryset=queryset)
        user = self.request.user
        if obj.is_public or user.is_staff or (user.is_authenticated and user.pk == obj.user_id):
            return obj
        if user.is_authenticated and user.role == "employer":
            from jobsapp.models import Applicant

            if Applicant.objects.filter(user_id=obj.user_id, job__user_id=user.pk).exists():
                return obj
        raise Http404("Candidate profile not found")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        obj = self.object
        user = self.request.user
        context["is_owner"] = user.is_authenticated and user.pk == obj.user_id
        # Contact details are only exposed publicly when the candidate opted in.
        context["show_contact"] = bool(
            obj.is_public
            and obj.show_contact_details
            or (user.is_authenticated and (user.pk == obj.user_id or user.is_staff))
        )
        context["show_resume"] = bool(user.is_authenticated and (user.pk == obj.user_id or user.is_staff))
        if user.is_authenticated and user.role == "employer" and not context["show_resume"]:
            from jobsapp.models import Applicant

            context["show_resume"] = Applicant.objects.filter(user_id=obj.user_id, job__user_id=user.pk).exists()
        return context


class CandidateProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = User
    form_class = EmployeeProfileUpdateForm
    template_name = "jobs/employee/edit-profile.html"
    context_object_name = "employee"
    success_url = reverse_lazy("accounts:employee-profile-update")
    login_url = reverse_lazy("accounts:login")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.role != "employee":
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        return self.request.user

    def get_success_url(self):
        return reverse_lazy("accounts:candidate-detail", kwargs={"slug": _get_employee_profile(self.request.user).slug})

    def _forms(self, **kwargs):
        user_form = self.get_form()
        profile = _get_employee_profile(self.request.user)
        profile_form_kwargs = {
            **kwargs,
            "user": self.request.user,
        }
        # Only pass data/files when explicitly supplied (POST).
        profile_form = CandidateProfileForm(instance=profile, **profile_form_kwargs)
        return user_form, profile_form

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        user_form, profile_form = self._forms()
        return self.render_to_response(self.get_context_data(user_form=user_form, profile_form=profile_form))

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        user_form, profile_form = self._forms(data=request.POST, files=request.FILES)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, "Profile updated successfully")
            return HttpResponseRedirect(self.get_success_url())
        return self.render_to_response(self.get_context_data(user_form=user_form, profile_form=profile_form))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = _get_employee_profile(self.request.user)
        context.setdefault(
            "profile_form", kwargs.get("profile_form") or CandidateProfileForm(instance=profile, user=self.request.user)
        )
        context["candidate_profile"] = profile
        context["completion_percentage"] = profile.completion_percentage
        context["experiences"] = profile.experiences.all()
        context["education_entries"] = profile.education_entries.all()
        context["projects"] = profile.projects.all()
        context["certifications"] = profile.certifications.all()
        context["languages"] = profile.languages.all()
        return context


class _ProfileEntryMixin(LoginRequiredMixin):
    login_url = reverse_lazy("accounts:login")
    entry_label = "Entry"
    template_name = "jobs/employee/profile-entry-form.html"
    success_url = reverse_lazy("accounts:employee-profile-update")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.role != "employee":
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return self.model.objects.filter(profile__user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["entry_label"] = self.entry_label
        return context


class ProfileEntryCreateView(_ProfileEntryMixin, CreateView):
    def form_valid(self, form):
        form.instance.profile = _get_employee_profile(self.request.user)
        messages.success(self.request, f"{self.entry_label} added")
        return super().form_valid(form)


class ProfileEntryUpdateView(_ProfileEntryMixin, UpdateView):
    def form_valid(self, form):
        messages.success(self.request, f"{self.entry_label} updated")
        return super().form_valid(form)


class ProfileEntryDeleteView(_ProfileEntryMixin, DeleteView):
    template_name = "jobs/employee/profile-entry-confirm-delete.html"

    def form_valid(self, form):
        messages.success(self.request, f"{self.entry_label} deleted")
        return super().form_valid(form)


class WorkExperienceCreateView(ProfileEntryCreateView):
    model = WorkExperience
    form_class = WorkExperienceForm
    entry_label = "Work experience"


class WorkExperienceUpdateView(ProfileEntryUpdateView):
    model = WorkExperience
    form_class = WorkExperienceForm
    entry_label = "Work experience"


class WorkExperienceDeleteView(ProfileEntryDeleteView):
    model = WorkExperience
    entry_label = "Work experience"


class EducationCreateView(ProfileEntryCreateView):
    model = Education
    form_class = EducationForm
    entry_label = "Education"


class EducationUpdateView(ProfileEntryUpdateView):
    model = Education
    form_class = EducationForm
    entry_label = "Education"


class EducationDeleteView(ProfileEntryDeleteView):
    model = Education
    entry_label = "Education"


class ProjectCreateView(ProfileEntryCreateView):
    model = Project
    form_class = ProjectForm
    entry_label = "Project"


class ProjectUpdateView(ProfileEntryUpdateView):
    model = Project
    form_class = ProjectForm
    entry_label = "Project"


class ProjectDeleteView(ProfileEntryDeleteView):
    model = Project
    entry_label = "Project"


class CertificationCreateView(ProfileEntryCreateView):
    model = Certification
    form_class = CertificationForm
    entry_label = "Certification"


class CertificationUpdateView(ProfileEntryUpdateView):
    model = Certification
    form_class = CertificationForm
    entry_label = "Certification"


class CertificationDeleteView(ProfileEntryDeleteView):
    model = Certification
    entry_label = "Certification"


class CandidateLanguageCreateView(ProfileEntryCreateView):
    model = CandidateLanguage
    form_class = CandidateLanguageForm
    entry_label = "Language"


class CandidateLanguageUpdateView(ProfileEntryUpdateView):
    model = CandidateLanguage
    form_class = CandidateLanguageForm
    entry_label = "Language"


class CandidateLanguageDeleteView(ProfileEntryDeleteView):
    model = CandidateLanguage
    entry_label = "Language"


class LogoutView(RedirectView):
    """
    Provides users the ability to logout
    """

    url = "/login"

    def get(self, request, *args, **kwargs):
        auth.logout(request)
        messages.success(request, "You are now logged out")
        return super(LogoutView, self).get(request, *args, **kwargs)

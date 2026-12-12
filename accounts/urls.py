from django.conf import settings
from django.conf.urls.static import static
from django.urls import path

from jobsapp.views import EmployerProfileEditView

from .views import *

app_name = "accounts"

urlpatterns = [
    path("employee/register/", RegisterEmployeeView.as_view(), name="employee-register"),
    path("employer/register/", RegisterEmployerView.as_view(), name="employer-register"),
    path("employee/profile/update/", CandidateProfileUpdateView.as_view(), name="employee-profile-update"),
    path("candidates/<slug:slug>/", CandidateProfileDetailView.as_view(), name="candidate-detail"),
    path("employee/profile/experience/", WorkExperienceCreateView.as_view(), name="work-experience-create"),
    path(
        "employee/profile/experience/<int:pk>/edit/", WorkExperienceUpdateView.as_view(), name="work-experience-update"
    ),
    path(
        "employee/profile/experience/<int:pk>/delete/",
        WorkExperienceDeleteView.as_view(),
        name="work-experience-delete",
    ),
    path("employee/profile/education/", EducationCreateView.as_view(), name="education-create"),
    path("employee/profile/education/<int:pk>/edit/", EducationUpdateView.as_view(), name="education-update"),
    path("employee/profile/education/<int:pk>/delete/", EducationDeleteView.as_view(), name="education-delete"),
    path("employee/profile/projects/", ProjectCreateView.as_view(), name="project-create"),
    path("employee/profile/projects/<int:pk>/edit/", ProjectUpdateView.as_view(), name="project-update"),
    path("employee/profile/projects/<int:pk>/delete/", ProjectDeleteView.as_view(), name="project-delete"),
    path("employee/profile/certifications/", CertificationCreateView.as_view(), name="certification-create"),
    path(
        "employee/profile/certifications/<int:pk>/edit/", CertificationUpdateView.as_view(), name="certification-update"
    ),
    path(
        "employee/profile/certifications/<int:pk>/delete/",
        CertificationDeleteView.as_view(),
        name="certification-delete",
    ),
    path("employee/profile/languages/", CandidateLanguageCreateView.as_view(), name="language-create"),
    path("employee/profile/languages/<int:pk>/edit/", CandidateLanguageUpdateView.as_view(), name="language-update"),
    path("employee/profile/languages/<int:pk>/delete/", CandidateLanguageDeleteView.as_view(), name="language-delete"),
    path("employer/profile/update/", EmployerProfileEditView.as_view(), name="employer-profile-update"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("login/", LoginView.as_view(), name="login"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

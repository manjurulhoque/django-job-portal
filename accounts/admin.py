from django.contrib import admin

from accounts.models import (
    CandidateLanguage,
    CandidateProfile,
    Certification,
    Education,
    Project,
    User,
    WorkExperience,
)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["email", "first_name", "last_name"]
    list_filter = ["is_staff", "is_active", "is_superuser"]
    search_fields = ["email", "first_name", "last_name"]
    list_per_page = 20
    list_max_show_all = 100
    list_display_links = ["email"]
    list_select_related = []


class WorkExperienceInline(admin.TabularInline):
    model = WorkExperience
    extra = 0


class EducationInline(admin.TabularInline):
    model = Education
    extra = 0


class ProjectInline(admin.TabularInline):
    model = Project
    extra = 0


class CertificationInline(admin.TabularInline):
    model = Certification
    extra = 0


class CandidateLanguageInline(admin.TabularInline):
    model = CandidateLanguage
    extra = 0


@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "headline", "current_location", "is_public", "open_to_work", "updated_at"]
    list_filter = ["is_public", "open_to_work", "open_to_remote"]
    search_fields = ["headline", "current_location", "user__email", "user__first_name", "user__last_name"]
    list_select_related = ["user"]
    filter_horizontal = ["tags"]
    inlines = [WorkExperienceInline, EducationInline, ProjectInline, CertificationInline, CandidateLanguageInline]

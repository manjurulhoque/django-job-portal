from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from django.utils.text import slugify

from accounts.managers import UserManager

GENDER_CHOICES = [
    ("male", "Male"),
    ("female", "Female"),
]


class User(AbstractUser):
    username = None
    role = models.CharField(max_length=12, error_messages={"required": "Role must be provided"})
    gender = models.CharField(max_length=10, blank=True, null=True, default="", choices=GENDER_CHOICES)
    email = models.EmailField(
        unique=True,
        blank=False,
        error_messages={"unique": "A user with that email already exists."},
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __unicode__(self):
        return self.email

    objects = UserManager()


class CandidateJobType(models.TextChoices):
    FULL_TIME = "1", "Full time"
    PART_TIME = "2", "Part time"
    INTERNSHIP = "3", "Internship"


class CandidateSalaryPeriod(models.TextChoices):
    MONTH = "month", "Per month"
    YEAR = "year", "Per year"
    HOUR = "hour", "Per hour"


class EmploymentType(models.TextChoices):
    FULL_TIME = "full_time", "Full time"
    PART_TIME = "part_time", "Part time"
    CONTRACT = "contract", "Contract"
    FREELANCE = "freelance", "Freelance"
    INTERNSHIP = "internship", "Internship"


class LanguageProficiency(models.TextChoices):
    NATIVE = "native", "Native"
    FLUENT = "fluent", "Fluent"
    PROFESSIONAL = "professional", "Professional"
    CONVERSATIONAL = "conversational", "Conversational"
    BASIC = "basic", "Basic"


class CandidateProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    headline = models.CharField(max_length=160, blank=True)
    summary = models.TextField(blank=True, help_text="Short professional summary")
    phone = models.CharField(max_length=30, blank=True)
    current_location = models.CharField(max_length=150, blank=True)
    profile_photo = models.ImageField(upload_to="candidate_photos/", blank=True, null=True)
    website_url = models.URLField(max_length=200, blank=True)
    linkedin_url = models.URLField(max_length=200, blank=True)
    github_url = models.URLField(max_length=200, blank=True)
    portfolio_url = models.URLField(max_length=200, blank=True)
    years_of_experience = models.PositiveIntegerField(null=True, blank=True)
    open_to_work = models.BooleanField(default=False)
    expected_salary_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    expected_salary_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    salary_currency = models.CharField(max_length=5, default="BDT")
    salary_period = models.CharField(
        choices=CandidateSalaryPeriod.choices, max_length=10, default=CandidateSalaryPeriod.MONTH
    )
    preferred_job_type = models.CharField(choices=CandidateJobType.choices, max_length=10, blank=True)
    preferred_category = models.ForeignKey(
        "categories.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="candidate_profiles"
    )
    open_to_remote = models.BooleanField(default=False)
    tags = models.ManyToManyField("tags.Tag", blank=True, related_name="candidate_profiles")
    primary_resume = models.ForeignKey(
        "resume_cv.ResumeCv",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="candidate_profiles",
    )
    is_public = models.BooleanField(default=False, help_text="Publish the public candidate page")
    show_contact_details = models.BooleanField(
        default=False, help_text="Show email and phone on the public page (only honoured when the profile is public)"
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.email} profile"

    def clean(self):
        super().clean()
        if (
            self.expected_salary_min is not None
            and self.expected_salary_max is not None
            and self.expected_salary_min > self.expected_salary_max
        ):
            raise ValidationError({"expected_salary_max": "Expected salary max must be at least the min."})
        if self.primary_resume_id and self.primary_resume.user_id != self.user_id:
            raise ValidationError({"primary_resume": "Primary resume must belong to this candidate."})

    def save(self, *args, **kwargs):
        if not self.slug:
            base = (
                slugify(f"{self.user.get_full_name() or self.user.email.split('@')[0]}-{self.user_id}")
                or f"candidate-{self.user_id}"
            )
            slug = base[:200]
            counter = 1
            while CandidateProfile.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                suffix = f"-{counter}"
                slug = f"{base[:200 - len(suffix)]}{suffix}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def completion_percentage(self):
        checks = [
            bool(self.headline),
            bool(self.summary.strip()),
            bool(self.phone),
            bool(self.current_location),
            bool(self.profile_photo),
            bool(self.website_url or self.linkedin_url or self.github_url or self.portfolio_url),
            self.tags.exists(),
            self.experiences.exists(),
            self.education_entries.exists(),
            bool(self.preferred_category_id or self.preferred_job_type),
        ]
        return round(sum(checks) / len(checks) * 100)


class ProfileEntry(models.Model):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class WorkExperience(ProfileEntry):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="experiences")
    title = models.CharField(max_length=150)
    company_name = models.CharField(max_length=150)
    location = models.CharField(max_length=150, blank=True)
    employment_type = models.CharField(choices=EmploymentType.choices, max_length=20, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-is_current", "-start_date", "-id"]

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date must be on or after the start date."})

    def save(self, *args, **kwargs):
        if self.is_current:
            self.end_date = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} at {self.company_name}"


class Education(ProfileEntry):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="education_entries")
    institution = models.CharField(max_length=200)
    degree = models.CharField(max_length=150, blank=True)
    field_of_study = models.CharField(max_length=150, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    grade = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-end_date", "-start_date", "-id"]

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date must be on or after the start date."})

    def __str__(self):
        return self.institution


class Project(ProfileEntry):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField(max_length=150)
    url = models.URLField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    technologies = models.CharField(max_length=255, blank=True, help_text="Comma-separated technologies")
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-start_date", "-id"]

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date must be on or after the start date."})

    def __str__(self):
        return self.title


class Certification(ProfileEntry):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="certifications")
    name = models.CharField(max_length=200)
    issuer = models.CharField(max_length=200, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    credential_url = models.URLField(max_length=300, blank=True)

    class Meta:
        ordering = ["-issue_date", "-id"]

    def clean(self):
        super().clean()
        if self.issue_date and self.expiry_date and self.expiry_date < self.issue_date:
            raise ValidationError({"expiry_date": "Expiry date must be on or after the issue date."})

    def __str__(self):
        return self.name


class CandidateLanguage(ProfileEntry):
    profile = models.ForeignKey(CandidateProfile, on_delete=models.CASCADE, related_name="languages")
    name = models.CharField(max_length=80)
    proficiency = models.CharField(
        choices=LanguageProficiency.choices, max_length=20, default=LanguageProficiency.PROFESSIONAL
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


@receiver(post_save, sender=User)
def create_candidate_profile(sender, instance, created, **kwargs):
    if created and instance.role == "employee":
        CandidateProfile.objects.get_or_create(user=instance)

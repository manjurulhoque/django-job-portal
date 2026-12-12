from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm

from accounts.models import (
    CandidateLanguage,
    CandidateProfile,
    Certification,
    Education,
    Project,
    User,
    WorkExperience,
)
from resume_cv.models import ResumeCv

GENDER_CHOICES = (("male", "Male"), ("female", "Female"))


class EmployeeRegistrationForm(UserCreationForm):
    # gender = forms.MultipleChoiceField(widget=forms.CheckboxSelectMultiple, choices=GENDER_CHOICES)
    first_name = forms.CharField(required=True)
    last_name = forms.CharField(required=True)

    def __init__(self, *args, **kwargs):
        super(EmployeeRegistrationForm, self).__init__(*args, **kwargs)
        self.fields["gender"].required = True
        self.fields["first_name"].label = "First Name"
        self.fields["last_name"].label = "Last Name"
        self.fields["password1"].label = "Password"
        self.fields["password2"].label = "Confirm Password"

        # self.fields['gender'].widget = forms.CheckboxInput()

        self.fields["first_name"].widget.attrs.update({"placeholder": "Enter First Name"})
        self.fields["last_name"].widget.attrs.update({"placeholder": "Enter Last Name"})
        self.fields["email"].widget.attrs.update({"placeholder": "Enter Email"})
        self.fields["password1"].widget.attrs.update({"placeholder": "Enter Password"})
        self.fields["password2"].widget.attrs.update({"placeholder": "Confirm Password"})

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "password1", "password2", "gender"]
        error_messages = {
            "first_name": {"required": "First name is required", "max_length": "Name is too long"},
            "last_name": {"required": "Last name is required", "max_length": "Last Name is too long"},
            "gender": {"required": "Gender is required"},
        }

    def clean_gender(self):
        gender = self.cleaned_data.get("gender")
        if not gender:
            raise forms.ValidationError("Gender is required")
        return gender

    def save(self, commit=True):
        user = super(UserCreationForm, self).save(commit=False)
        user.role = "employee"
        if commit:
            user.save()
        return user


class EmployerRegistrationForm(UserCreationForm):
    first_name = forms.CharField(required=True)
    last_name = forms.CharField(required=True)

    def __init__(self, *args, **kwargs):
        super(EmployerRegistrationForm, self).__init__(*args, **kwargs)
        self.fields["first_name"].label = "Company Name"
        self.fields["last_name"].label = "Company Address"
        self.fields["password1"].label = "Password"
        self.fields["password2"].label = "Confirm Password"

        self.fields["first_name"].widget.attrs.update({"placeholder": "Enter Company Name"})
        self.fields["last_name"].widget.attrs.update({"placeholder": "Enter Company Address"})
        self.fields["email"].widget.attrs.update({"placeholder": "Enter Email"})
        self.fields["password1"].widget.attrs.update({"placeholder": "Enter Password"})
        self.fields["password2"].widget.attrs.update({"placeholder": "Confirm Password"})

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "password1", "password2"]
        error_messages = {
            "first_name": {"required": "First name is required", "max_length": "Name is too long"},
            "last_name": {"required": "Last name is required", "max_length": "Last Name is too long"},
        }

    def save(self, commit=True):
        user = super(UserCreationForm, self).save(commit=False)
        user.role = "employer"
        if commit:
            user.save()
        return user


class UserLoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = None
        self.fields["email"].widget.attrs.update({"placeholder": "Enter Email"})
        self.fields["password"].widget.attrs.update({"placeholder": "Enter Password"})

    # One generic message for every credential failure (unknown email, wrong
    # password, or an inactive account) so the form never reveals whether an
    # account exists for a given email address.
    INVALID_CREDENTIALS_MESSAGE = "Invalid email or password. Please check your details and try again."

    def clean(self, *args, **kwargs):
        email = self.cleaned_data.get("email")
        password = self.cleaned_data.get("password")

        if email and password:
            self.user = authenticate(email=email, password=password)

            if self.user is None:
                raise forms.ValidationError(self.INVALID_CREDENTIALS_MESSAGE)

        return super(UserLoginForm, self).clean(*args, **kwargs)

    def get_user(self):
        return self.user


class EmployeeProfileUpdateForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super(EmployeeProfileUpdateForm, self).__init__(*args, **kwargs)
        self.fields["first_name"].widget.attrs.update({"placeholder": "Enter First Name"})
        self.fields["last_name"].widget.attrs.update({"placeholder": "Enter Last Name"})

    class Meta:
        model = User
        fields = ["first_name", "last_name", "gender"]


class CandidateProfileForm(forms.ModelForm):
    class Meta:
        model = CandidateProfile
        exclude = ("user", "slug", "created_at", "updated_at")
        widgets = {
            "tags": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["primary_resume"].queryset = ResumeCv.objects.filter(user=user).order_by("-updated_at")
        self.fields["salary_currency"].required = False
        self.fields["salary_period"].required = False
        for name in (
            "headline",
            "phone",
            "current_location",
            "website_url",
            "linkedin_url",
            "github_url",
            "portfolio_url",
            "years_of_experience",
            "expected_salary_min",
            "expected_salary_max",
            "salary_currency",
        ):
            if name in self.fields:
                self.fields[name].widget.attrs.setdefault("class", "form-control")
        for name in ("summary",):
            self.fields[name].widget.attrs["class"] = "form-control"
            self.fields[name].widget.attrs["rows"] = 4
        for name in ("preferred_job_type", "salary_period", "preferred_category", "primary_resume"):
            self.fields[name].widget.attrs.setdefault("class", "form-control")
        labels = {
            "open_to_work": "Open to work",
            "open_to_remote": "Open to remote work",
            "is_public": "Publish public profile",
            "show_contact_details": "Show email & phone on public profile",
            "tags": "Skills",
        }
        for name, label in labels.items():
            self.fields[name].label = label

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo:
            if photo.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Profile photo should not exceed 5MB.")
            content_type = getattr(photo, "content_type", "")
            if content_type and not content_type.startswith("image/"):
                raise forms.ValidationError("Please upload a valid image file.")
        return photo

    def clean(self):
        cleaned = super().clean()
        salary_min = cleaned.get("expected_salary_min")
        salary_max = cleaned.get("expected_salary_max")
        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            self.add_error("expected_salary_max", "Expected salary max must be at least the min.")
        return cleaned


class _DateRangeForm(forms.ModelForm):
    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("start_date") or cleaned.get("issue_date")
        end = cleaned.get("end_date") or cleaned.get("expiry_date")
        if start and end and end < start:
            field = "expiry_date" if "expiry_date" in cleaned and "end_date" not in cleaned else "end_date"
            self.add_error(field, "End date must be on or after the start date.")
        return cleaned


def _date_widget():
    return forms.DateInput(attrs={"class": "form-control", "type": "date"})


class WorkExperienceForm(_DateRangeForm):
    class Meta:
        model = WorkExperience
        exclude = ("profile", "created_at", "updated_at")
        widgets = {"start_date": _date_widget(), "end_date": _date_widget()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class EducationForm(_DateRangeForm):
    class Meta:
        model = Education
        exclude = ("profile", "created_at", "updated_at")
        widgets = {"start_date": _date_widget(), "end_date": _date_widget()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class ProjectForm(_DateRangeForm):
    class Meta:
        model = Project
        exclude = ("profile", "created_at", "updated_at")
        widgets = {"start_date": _date_widget(), "end_date": _date_widget()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class CertificationForm(_DateRangeForm):
    class Meta:
        model = Certification
        exclude = ("profile", "created_at", "updated_at")
        widgets = {"issue_date": _date_widget(), "expiry_date": _date_widget()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class CandidateLanguageForm(forms.ModelForm):
    class Meta:
        model = CandidateLanguage
        exclude = ("profile", "created_at", "updated_at")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class EmployerProfileUpdateForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super(EmployerProfileUpdateForm, self).__init__(*args, **kwargs)
        self.fields["first_name"].widget.attrs["placeholder"] = "Company name"
        self.fields["last_name"].widget.attrs["placeholder"] = "Company address"
        self.fields["first_name"].label = "Company name"
        self.fields["last_name"].label = "Company address"

    class Meta:
        model = User
        fields = ["first_name", "last_name"]

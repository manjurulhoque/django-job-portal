from django.shortcuts import get_object_or_404
from rest_framework import serializers

from categories.models import Category
from categories.serializers import CategorySerializer
from resume_cv.models import ResumeCv
from tags.api.serializers import TagSerializer
from tags.models import Tag

from ..models import *


class UserSerializer(serializers.ModelSerializer):
    def __init__(self, *args, **kwargs):
        kwargs["partial"] = True
        super(UserSerializer, self).__init__(*args, **kwargs)

    class Meta:
        model = User
        # fields = "__all__"
        exclude = ("password", "user_permissions", "groups", "is_staff", "is_active", "is_superuser", "last_login")


class UserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, style={"input_type": "password"})
    password2 = serializers.CharField(style={"input_type": "password"}, write_only=True, label="Confirm password")

    class Meta:
        model = User
        fields = ["email", "password", "password2", "gender", "role"]
        extra_kwargs = {"password": {"write_only": True}}

    def validate(self, attrs):
        if attrs.get("password") != attrs.get("password2"):
            raise serializers.ValidationError({"password2": "Password fields didn't match."})
        return attrs

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError({"email": "Email addresses must be unique."})
        return value

    def create(self, validated_data):
        email = validated_data["email"]
        password = validated_data["password"]
        gender = validated_data["gender"]
        role = validated_data["role"]
        user = User(email=email, gender=gender, role=role)
        user.set_password(password)
        user.save()
        return user


class _EntrySerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)


class WorkExperienceSerializer(_EntrySerializer):
    class Meta:
        model = WorkExperience
        fields = (
            "id",
            "title",
            "company_name",
            "location",
            "employment_type",
            "start_date",
            "end_date",
            "is_current",
            "description",
        )


class EducationSerializer(_EntrySerializer):
    class Meta:
        model = Education
        fields = ("id", "institution", "degree", "field_of_study", "start_date", "end_date", "grade", "description")


class ProjectSerializer(_EntrySerializer):
    class Meta:
        model = Project
        fields = ("id", "title", "url", "description", "technologies", "start_date", "end_date")


class CertificationSerializer(_EntrySerializer):
    class Meta:
        model = Certification
        fields = ("id", "name", "issuer", "issue_date", "expiry_date", "credential_url")


class CandidateLanguageSerializer(_EntrySerializer):
    class Meta:
        model = CandidateLanguage
        fields = ("id", "name", "proficiency")


_ENTRY_SERIALIZERS = {
    "experiences": (WorkExperience, WorkExperienceSerializer),
    "education_entries": (Education, EducationSerializer),
    "projects": (Project, ProjectSerializer),
    "certifications": (Certification, CertificationSerializer),
    "languages": (CandidateLanguage, CandidateLanguageSerializer),
}


class CandidateProfileReadSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    preferred_category = CategorySerializer(read_only=True)
    primary_resume = serializers.SerializerMethodField()
    experiences = WorkExperienceSerializer(many=True, read_only=True)
    education_entries = EducationSerializer(many=True, read_only=True)
    projects = ProjectSerializer(many=True, read_only=True)
    certifications = CertificationSerializer(many=True, read_only=True)
    languages = CandidateLanguageSerializer(many=True, read_only=True)
    completion_percentage = serializers.SerializerMethodField()

    class Meta:
        model = CandidateProfile
        fields = (
            "id",
            "slug",
            "headline",
            "summary",
            "phone",
            "current_location",
            "profile_photo",
            "website_url",
            "linkedin_url",
            "github_url",
            "portfolio_url",
            "years_of_experience",
            "open_to_work",
            "expected_salary_min",
            "expected_salary_max",
            "salary_currency",
            "salary_period",
            "preferred_job_type",
            "preferred_category",
            "open_to_remote",
            "tags",
            "primary_resume",
            "is_public",
            "show_contact_details",
            "completion_percentage",
            "experiences",
            "education_entries",
            "projects",
            "certifications",
            "languages",
            "created_at",
            "updated_at",
        )

    def get_primary_resume(self, obj):
        if not obj.primary_resume_id:
            return None
        resume = obj.primary_resume
        return {"id": resume.id, "name": resume.name, "code": str(resume.code)}

    def get_completion_percentage(self, obj):
        return obj.completion_percentage


class CandidateProfileWriteSerializer(serializers.ModelSerializer):
    tags = serializers.PrimaryKeyRelatedField(queryset=Tag.objects.all(), many=True, required=False)
    preferred_category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), required=False, allow_null=True
    )
    primary_resume = serializers.PrimaryKeyRelatedField(
        queryset=ResumeCv.objects.all(), required=False, allow_null=True
    )
    experiences = WorkExperienceSerializer(many=True, required=False)
    education_entries = EducationSerializer(many=True, required=False)
    projects = ProjectSerializer(many=True, required=False)
    certifications = CertificationSerializer(many=True, required=False)
    languages = CandidateLanguageSerializer(many=True, required=False)

    class Meta:
        model = CandidateProfile
        fields = (
            "id",
            "slug",
            "headline",
            "summary",
            "phone",
            "current_location",
            "profile_photo",
            "website_url",
            "linkedin_url",
            "github_url",
            "portfolio_url",
            "years_of_experience",
            "open_to_work",
            "expected_salary_min",
            "expected_salary_max",
            "salary_currency",
            "salary_period",
            "preferred_job_type",
            "preferred_category",
            "open_to_remote",
            "tags",
            "primary_resume",
            "is_public",
            "show_contact_details",
            "experiences",
            "education_entries",
            "projects",
            "certifications",
            "languages",
        )
        read_only_fields = ("id", "slug")
        extra_kwargs = {name: {"required": False} for name in fields if name not in ("tags",)}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and getattr(request, "user", None) and request.user.is_authenticated:
            self.fields["primary_resume"].queryset = ResumeCv.objects.filter(user=request.user)

    def validate_primary_resume(self, value):
        if value is None:
            return value
        request = self.context.get("request")
        user = getattr(request, "user", None) if request else None
        owner_id = user.pk if user and user.is_authenticated else (self.instance.user_id if self.instance else None)
        if owner_id is not None and value.user_id != owner_id:
            raise serializers.ValidationError("Primary resume must belong to this candidate.")
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        salary_min = attrs.get("expected_salary_min", self.instance.expected_salary_min if self.instance else None)
        salary_max = attrs.get("expected_salary_max", self.instance.expected_salary_max if self.instance else None)
        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            raise serializers.ValidationError({"expected_salary_max": "Expected salary max must be at least the min."})
        profile = self.instance
        if profile:
            for field_name, (model, _) in _ENTRY_SERIALIZERS.items():
                for item in attrs.get(field_name) or []:
                    entry_id = (item or {}).get("id")
                    if entry_id and not model.objects.filter(id=entry_id, profile=profile).exists():
                        raise serializers.ValidationError({field_name: "An entry does not belong to this profile."})
        return attrs

    def update(self, instance, validated_data):
        entry_data = {}
        for field_name in _ENTRY_SERIALIZERS:
            if field_name in validated_data:
                entry_data[field_name] = validated_data.pop(field_name)
        instance = super().update(instance, validated_data)
        for field_name, (model, _) in _ENTRY_SERIALIZERS.items():
            manager = getattr(instance, field_name)
            if field_name not in entry_data:
                if not self.partial:
                    manager.all().delete()
                continue
            kept_ids = []
            for item in entry_data[field_name] or []:
                item = dict(item)
                entry_id = item.pop("id", None)
                if entry_id:
                    entry = get_object_or_404(model, id=entry_id, profile=instance)
                    for key, value in item.items():
                        setattr(entry, key, value)
                    entry.save()
                else:
                    entry = model.objects.create(profile=instance, **item)
                kept_ids.append(entry.id)
            manager.exclude(id__in=kept_ids).delete()
        return instance

    def to_representation(self, instance):
        return CandidateProfileReadSerializer(instance, context=self.context).data


class CandidateProfileCombinedReadSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    gender = serializers.CharField(read_only=True, allow_blank=True)
    role = serializers.CharField(read_only=True)
    profile = serializers.SerializerMethodField()

    def get_profile(self, obj):
        profile = CandidateProfile.objects.filter(user=obj).first()
        return CandidateProfileReadSerializer(profile, context=self.context).data if profile else None


class CandidateProfileCombinedWriteSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False)
    gender = serializers.ChoiceField(choices=[("male", "Male"), ("female", "Female"), ("", "Blank")], required=False)
    profile = CandidateProfileWriteSerializer(required=False)

    def validate_email(self, value):
        user = self.instance
        if value and User.objects.filter(email=value).exclude(pk=user.pk if user else None).exists():
            raise serializers.ValidationError("A user with that email already exists.")
        return value

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("profile", None)
        for field in ("first_name", "last_name", "email", "gender"):
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        instance.save()
        if profile_data is not None:
            profile, _ = CandidateProfile.objects.get_or_create(user=instance)
            serializer = CandidateProfileWriteSerializer(
                profile, data=profile_data, partial=self.partial, context=self.context
            )  # noqa: E501
            serializer.update(profile, profile_data)
        return instance

    def to_representation(self, instance):
        return CandidateProfileCombinedReadSerializer(instance, context=self.context).data


class SocialSerializer(serializers.Serializer):
    """
    Serializer which accepts an OAuth2 access token and provider.
    """

    provider = serializers.CharField(max_length=255, required=True)
    access_token = serializers.CharField(max_length=4096, required=True, trim_whitespace=True)

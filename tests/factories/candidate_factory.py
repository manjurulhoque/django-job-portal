import factory

from accounts.models import (
    CandidateLanguage,
    CandidateProfile,
    Education,
    WorkExperience,
)
from tests.factories.user_factory import UserFactory


class CandidateProfileFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = CandidateProfile

    user = factory.SubFactory(UserFactory, role="employee")
    headline = factory.Faker("job")
    current_location = factory.Faker("city")

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        user = kwargs.get("user")
        existing = CandidateProfile.objects.filter(user=user).first() if user else None
        if existing:
            for key, value in kwargs.items():
                setattr(existing, key, value)
            existing.save()
            return existing
        return super()._create(model_class, *args, **kwargs)


class WorkExperienceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = WorkExperience

    profile = factory.SubFactory(CandidateProfileFactory)
    title = factory.Faker("job")
    company_name = factory.Faker("company")
    start_date = factory.Faker("date_this_decade")


class EducationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Education

    profile = factory.SubFactory(CandidateProfileFactory)
    institution = factory.Faker("company")


class CandidateLanguageFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = CandidateLanguage

    profile = factory.SubFactory(CandidateProfileFactory)
    name = "English"

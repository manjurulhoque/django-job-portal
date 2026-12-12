from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import translation
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import CandidateProfile, WorkExperience
from tags.models import Tag
from tests.factories.candidate_factory import CandidateProfileFactory

User = get_user_model()


class CandidateProfileModelTests(TestCase):
    def test_employee_gets_profile_employer_does_not(self):
        employee = User.objects.create_user(email="emp@example.com", password="Pass1234", role="employee")
        employer = User.objects.create_user(email="boss@example.com", password="Pass1234", role="employer")
        self.assertTrue(hasattr(employee, "profile"))
        self.assertFalse(CandidateProfile.objects.filter(user=employer).exists())

    def test_salary_range_validation(self):
        profile = CandidateProfileFactory(expected_salary_min=Decimal("100"), expected_salary_max=Decimal("50"))
        with self.assertRaises(ValidationError):
            profile.clean()

    def test_experience_date_validation(self):
        profile = CandidateProfileFactory()
        exp = WorkExperience(
            profile=profile, title="Dev", company_name="X", start_date=date(2024, 1, 1), end_date=date(2023, 1, 1)
        )
        with self.assertRaises(ValidationError):
            exp.clean()

    def test_migration_backfill_generates_unique_slugs(self):
        # Regression: historical migration models bypass CandidateProfile.save(),
        # so the backfill must supply a distinct slug per employee (previously
        # every row got slug='' and the 2nd employee violated UNIQUE(slug)).
        import importlib

        migration = importlib.import_module(
            "accounts.migrations.0002_candidateprofile_candidatelanguage_certification_and_more"
        )
        u1 = User.objects.create_user(email="m1@example.com", password="Pass1234", role="employee", first_name="Ann", last_name="A")
        u2 = User.objects.create_user(email="m2@example.com", password="Pass1234", role="employee", first_name="Ann", last_name="A")
        u3 = User.objects.create_user(email="m3@example.com", password="Pass1234", role="employee")
        CandidateProfile.objects.filter(user__in=[u1, u2, u3]).delete()

        from django.apps import apps as django_apps

        migration.backfill_candidate_profiles(django_apps, None)

        profiles = CandidateProfile.objects.filter(user__in=[u1, u2, u3])
        self.assertEqual(profiles.count(), 3)
        slugs = list(profiles.values_list("slug", flat=True))
        self.assertTrue(all(slugs))
        self.assertEqual(len(set(slugs)), 3)

    def test_completion_percentage_and_slug(self):
        profile = CandidateProfileFactory()
        profile.user.first_name = "Jane"
        profile.user.last_name = "Doe"
        profile.user.save()
        profile.headline = "Engineer"
        profile.summary = "Summary"
        profile.save()
        self.assertTrue(profile.slug)
        self.assertGreater(profile.completion_percentage, 0)


class CandidateProfileWebTests(TestCase):
    def setUp(self):
        self.lang = translation.get_language()
        self.employee = User.objects.create_user(
            email="emp@example.com", password="Pass1234", role="employee", first_name="Jane", last_name="Doe"
        )
        self.other = User.objects.create_user(email="other@example.com", password="Pass1234", role="employee")
        self.employer = User.objects.create_user(email="boss@example.com", password="Pass1234", role="employer")
        self.profile = self.employee.profile
        self.profile.headline = "Backend Engineer"
        self.profile.is_public = True
        self.profile.save()
        self.exp = WorkExperience.objects.create(
            profile=self.profile, title="Developer", company_name="Acme", start_date=date(2023, 1, 1), is_current=True
        )

    def test_public_profile_visible_anonymously_without_contact(self):
        response = self.client.get(reverse("accounts:candidate-detail", kwargs={"slug": self.profile.slug}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Backend Engineer")
        self.assertNotContains(response, "emp@example.com")

    def test_private_profile_404_for_anonymous(self):
        self.profile.is_public = False
        self.profile.save()
        response = self.client.get(reverse("accounts:candidate-detail", kwargs={"slug": self.profile.slug}))
        self.assertEqual(response.status_code, 404)

    def test_contact_shown_when_opted_in(self):
        self.profile.show_contact_details = True
        self.profile.phone = "012345"
        self.profile.save()
        response = self.client.get(reverse("accounts:candidate-detail", kwargs={"slug": self.profile.slug}))
        self.assertContains(response, "emp@example.com")
        self.assertContains(response, "012345")

    def test_edit_page_requires_employee(self):
        self.client.login(email="emp@example.com", password="Pass1234")
        response = self.client.get(reverse("accounts:employee-profile-update"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Developer")
        self.client.logout()
        self.client.login(email="boss@example.com", password="Pass1234")
        response = self.client.get(reverse("accounts:employee-profile-update"))
        self.assertEqual(response.status_code, 403)

    def test_cannot_edit_other_employees_experience(self):
        self.client.login(email="other@example.com", password="Pass1234")
        response = self.client.get(reverse("accounts:work-experience-update", kwargs={"pk": self.exp.pk}))
        self.assertEqual(response.status_code, 404)

    def test_post_profile_update(self):
        tag = Tag.objects.create(name="Python")
        self.client.login(email="emp@example.com", password="Pass1234")
        response = self.client.post(
            reverse("accounts:employee-profile-update"),
            {
                "first_name": "Janet",
                "last_name": "Doe",
                "gender": "female",
                "headline": "Senior Backend Engineer",
                "current_location": "Dhaka",
                "tags": [str(tag.pk)],
                "is_public": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.headline, "Senior Backend Engineer")
        self.assertTrue(self.profile.is_public)
        self.assertIn(tag, self.profile.tags.all())

    def test_create_experience_entry(self):
        self.client.login(email="emp@example.com", password="Pass1234")
        response = self.client.post(
            reverse("accounts:work-experience-create"),
            {"title": "Senior Dev", "company_name": "Beta", "start_date": "2024-02-01", "is_current": "on"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(WorkExperience.objects.filter(title="Senior Dev", profile=self.profile).exists())


class CandidateProfileAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="api@example.com", password="Pass1234", role="employee", first_name="A", last_name="B"
        )
        self.tag = Tag.objects.create(name="Django")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.url = reverse("accounts.api:employee-profile")

    def test_get_profile_shape(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], self.user.email)
        self.assertEqual(response.data["role"], "employee")
        self.assertIn("profile", response.data)
        self.assertIn("completion_percentage", response.data["profile"])

    def test_patch_nested_profile_with_tags_and_experience(self):
        payload = {
            "first_name": "Jane",
            "profile": {
                "headline": "Django Developer",
                "current_location": "Dhaka",
                "tags": [self.tag.pk],
                "experiences": [
                    {"title": "Dev", "company_name": "Acme", "start_date": "2023-01-01", "is_current": True}
                ],
            },
        }
        response = self.client.patch(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["profile"]["headline"], "Django Developer")
        self.assertEqual(response.data["profile"]["tags"][0]["name"], "Django")
        self.assertEqual(response.data["profile"]["experiences"][0]["company_name"], "Acme")
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.headline, "Django Developer")

    def test_patch_updates_then_removes_experience_on_put(self):
        exp = WorkExperience.objects.create(
            profile=self.user.profile, title="Dev", company_name="Acme", start_date=date(2023, 1, 1)
        )
        response = self.client.patch(
            self.url,
            {
                "profile": {
                    "experiences": [
                        {"id": exp.pk, "title": "Senior Dev", "company_name": "Acme", "start_date": "2023-01-01"}
                    ]
                }
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        exp.refresh_from_db()
        self.assertEqual(exp.title, "Senior Dev")

    def test_put_clears_omitted_experiences(self):
        exp = WorkExperience.objects.create(
            profile=self.user.profile, title="Dev", company_name="Acme", start_date=date(2023, 1, 1)
        )
        response = self.client.put(self.url, {"profile": {"headline": "Engineer", "experiences": []}}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(WorkExperience.objects.filter(pk=exp.pk).exists())

    def test_employer_forbidden(self):
        employer = User.objects.create_user(email="boss2@example.com", password="Pass1234", role="employer")
        self.client.force_authenticate(user=employer)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

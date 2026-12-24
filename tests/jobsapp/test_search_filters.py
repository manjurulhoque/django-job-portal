from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from jobsapp.forms import CreateJobForm
from jobsapp.models import Job, JobStatus
from tests.factories.category_factory import CategoryFactory
from tests.factories.job_factory import CompanyFactory, JobFactory
from tests.factories.tag_factory import TagFactory
from tests.factories.user_factory import UserFactory


class AdvancedSearchFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.django_tag = TagFactory(name="Django")
        cls.python_tag = TagFactory(name="Python")
        cls.react_tag = TagFactory(name="React")
        cls.figma_tag = TagFactory(name="Figma")
        now = timezone.now()

        cls.senior = JobFactory(
            title="Senior Django Developer",
            location="Dhaka, Bangladesh",
            type="1",
            workplace_type="remote",
            experience_level="senior",
            salary=0,
            salary_min=Decimal("80000"),
            salary_max=Decimal("120000"),
            salary_currency="BDT",
            salary_period="month",
            application_deadline=now + timedelta(days=60),
            is_featured=True,
        )
        cls.senior.tags.set([cls.django_tag, cls.python_tag])

        cls.junior = JobFactory(
            title="Junior Frontend Developer",
            location="Chattogram, Bangladesh",
            type="3",
            workplace_type="on_site",
            experience_level="entry",
            salary=30000,
            salary_min=None,
            salary_max=None,
            salary_currency="BDT",
            salary_period="month",
            application_deadline=now + timedelta(days=60),
        )
        cls.junior.tags.set([cls.react_tag])

        cls.designer = JobFactory(
            title="Product Designer",
            location="Dhaka, Bangladesh",
            type="2",
            workplace_type="hybrid",
            experience_level="mid",
            salary=0,
            salary_min=Decimal("40000"),
            salary_max=Decimal("60000"),
            salary_currency="USD",
            salary_period="year",
            application_deadline=now + timedelta(days=3),
        )
        cls.designer.tags.set([cls.figma_tag])
        # created_at has a default (not auto_now), so queryset update is safe.
        Job.objects.filter(pk=cls.designer.pk).update(created_at=now - timedelta(days=10))
        cls.category = cls.senior.category

        cls.draft = JobFactory(
            title="Draft Django Developer",
            location="Dhaka, Bangladesh",
            workplace_type="remote",
            experience_level="senior",
            status=JobStatus.DRAFT,
            application_deadline=now + timedelta(days=60),
        )
        cls.expired = JobFactory(
            title="Expired Django Developer",
            location="Dhaka, Bangladesh",
            workplace_type="remote",
            experience_level="senior",
            application_deadline=now - timedelta(days=1),
        )

    def _web_ids(self, params):
        response = self.client.get(reverse("jobs:search"), params)
        self.assertEqual(response.status_code, 200)
        return {job.id for job in response.context["jobs"]}

    def test_no_filters_returns_only_published_unexpired_jobs(self):
        ids = self._web_ids({})
        self.assertEqual(ids, {self.senior.id, self.junior.id, self.designer.id})

    def test_workplace_and_experience_filters(self):
        self.assertEqual(self._web_ids({"workplace_type": "remote"}), {self.senior.id})
        self.assertEqual(self._web_ids({"workplace_type": ["remote", "hybrid"]}), {self.senior.id, self.designer.id})
        self.assertEqual(self._web_ids({"experience_level": "entry"}), {self.junior.id})
        self.assertEqual(self._web_ids({"remote": "1"}), {self.senior.id})

    def test_type_filter_multiple_values(self):
        self.assertEqual(self._web_ids({"type": ["1", "2"]}), {self.senior.id, self.designer.id})

    def test_salary_overlap_uses_range_and_legacy_fallback(self):
        # Senior max is 120k; junior legacy salary is 30k; designer max is 60k.
        self.assertEqual(self._web_ids({"salary_min": "100000"}), {self.senior.id})
        # Senior min is 80k (excluded); designer min 40k and junior legacy 30k qualify.
        self.assertEqual(self._web_ids({"salary_max": "50000"}), {self.junior.id, self.designer.id})
        self.assertEqual(self._web_ids({"salary_currency": "USD"}), {self.designer.id})

    def test_tags_require_all_selected(self):
        self.assertEqual(self._web_ids({"tags": [str(self.django_tag.pk), str(self.python_tag.pk)]}), {self.senior.id})
        self.assertEqual(self._web_ids({"tags": [str(self.django_tag.pk), str(self.react_tag.pk)]}), set())

    def test_featured_posted_and_closing_filters(self):
        self.assertEqual(self._web_ids({"featured": "1"}), {self.senior.id})
        self.assertEqual(self._web_ids({"posted_within": "7"}), {self.senior.id, self.junior.id})
        self.assertEqual(self._web_ids({"closing_within": "7"}), {self.designer.id})

    def test_combined_position_location_category(self):
        ids = self._web_ids({"position": "django", "location": "dhaka", "category": str(self.senior.category_id)})
        self.assertEqual(ids, {self.senior.id})

    def test_invalid_salary_value_is_ignored(self):
        ids = self._web_ids({"salary_min": "not-a-number"})
        self.assertEqual(ids, {self.senior.id, self.junior.id, self.designer.id})


class AdvancedSearchApiFilterTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Build fresh, dedicated rows for this class.
        now = timezone.now()
        cls.senior = JobFactory(
            title="API Django Developer",
            location="Dhaka",
            type="1",
            workplace_type="remote",
            experience_level="senior",
            salary_min=Decimal("90000"),
            salary_max=Decimal("150000"),
            application_deadline=now + timedelta(days=30),
            is_featured=True,
        )
        cls.entry = JobFactory(
            title="API Support Engineer",
            location="Khulna",
            type="3",
            workplace_type="on_site",
            experience_level="entry",
            salary=25000,
            salary_min=None,
            salary_max=None,
            application_deadline=now + timedelta(days=30),
        )

    def _ids(self, url_name, params):
        response = self.client.get(reverse(url_name), params)
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        results = payload["results"] if isinstance(payload, dict) and "results" in payload else payload
        return {job["id"] for job in results}

    def test_job_list_advanced_filters(self):
        self.assertEqual(
            self._ids("jobs-api:job-list", {"workplace_type": "remote", "salary_min": "100000", "featured": "1"}),
            {self.senior.id},
        )
        self.assertEqual(
            self._ids("jobs-api:job-list", {"experience_level": ["senior", "entry"], "q": "API"}),
            {self.senior.id, self.entry.id},
        )
        self.assertEqual(
            self._ids("jobs-api:job-list", {"category": self.senior.category.slug}),
            {self.senior.id},
        )

    def test_search_api_advanced_filters_and_ordering(self):
        self.assertEqual(
            self._ids("jobs-api:search", {"type": "3", "salary_max": "30000"}),
            {self.entry.id},
        )
        response = self.client.get(reverse("jobs-api:job-list"), {"ordering": "salary_high"})
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        # The 150k senior role ranks first.
        self.assertEqual(results[0]["id"], self.senior.id)


class DeadlineDayTests(TestCase):
    def setUp(self):
        self.today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)

    def test_job_is_listed_on_its_deadline_day(self):
        # the create form saves the chosen date as midnight
        job = JobFactory(application_deadline=self.today)

        response = self.client.get(reverse("jobs:jobs"))

        self.assertEqual(list(response.context["jobs"]), [job])

    def test_api_lists_and_shows_job_on_its_deadline_day(self):
        job = JobFactory(application_deadline=self.today)

        for url_name in ("jobs-api:job-list", "jobs-api:search"):
            results = self.client.get(reverse(url_name)).json()
            results = results["results"] if isinstance(results, dict) else results
            self.assertEqual([item["id"] for item in results], [job.id], url_name)
        self.assertEqual(self.client.get(reverse("jobs-api:job-detail", args=(job.id,))).status_code, 200)

    def test_job_is_not_listed_after_its_deadline_day(self):
        JobFactory(application_deadline=self.today - timedelta(seconds=1))

        response = self.client.get(reverse("jobs:jobs"))

        self.assertEqual(list(response.context["jobs"]), [])

    def test_job_posted_with_todays_date_is_listed(self):
        user = UserFactory(role="employer")
        form = CreateJobForm(
            data={
                "title": "Developer",
                "description": "Python developer",
                "location": "Dhaka",
                "type": "1",
                "vacancy": 1,
                "workplace_type": "on_site",
                "experience_level": "entry",
                "status": "published",
                "salary_currency": "BDT",
                "salary_period": "month",
                "category": CategoryFactory().id,
                "company": CompanyFactory(user=user).id,
                "tags": [TagFactory().id],
                "application_deadline": timezone.localdate().isoformat(),
            }
        )
        form.instance.user = user
        self.assertTrue(form.is_valid(), form.errors)
        job = form.save()

        response = self.client.get(reverse("jobs:jobs"))

        self.assertEqual(list(response.context["jobs"]), [job])

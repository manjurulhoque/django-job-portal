from django.forms.models import model_to_dict
from django.test import TestCase
from django.urls import reverse

from jobsapp.models import Job
from tests.factories.job_factory import JobFactory
from tests.factories.tag_factory import TagFactory


class TestHomeView(TestCase):
    def test_context(self):
        response = self.client.get(reverse("jobs:home"))
        self.assertGreaterEqual(len(response.context["jobs"]), 0)

    def test_template_used(self):
        response = self.client.get(reverse("jobs:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "home.html")


class TestSearchView(TestCase):
    def setUp(self):
        self.url = reverse("jobs:search")
        super().setUp()

    def test_empty_query(self):
        jobs = Job.objects.filter(title__contains="software")
        response = self.client.get(self.url + "?position=software")
        self.assertFalse(b"We have found %a jobs" % str(jobs.count()) in response.content.lower())


class TestJobDetailsView(TestCase):
    def test_details(self):
        response = self.client.get(reverse("jobs:jobs-detail", args=(1,)))
        self.assertEqual(response.status_code, 404)


class TestJobUpdateView(TestCase):
    def test_unchecked_tag_is_removed(self):
        job = JobFactory(company__user__role="employer")
        kept, removed = TagFactory(name="Python"), TagFactory(name="PHP")
        job.tags.set([kept, removed])
        self.client.force_login(job.user)

        data = {k: v for k, v in model_to_dict(job).items() if v not in (None, "")}
        data["application_deadline"] = job.application_deadline.date()
        data["tags"] = [kept.id]
        response = self.client.post(reverse("jobs:employer-jobs-edit", args=(job.id,)), data)

        self.assertRedirects(response, reverse("jobs:employer-dashboard"))
        self.assertEqual(list(job.tags.all()), [kept])

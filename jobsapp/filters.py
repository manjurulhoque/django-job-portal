"""Advanced job-search filtering built on django-filter.

``JobFilter`` is used directly by the REST API (via
``filterset_class`` + ``DjangoFilterBackend``) and through the thin
``filter_jobs()`` adapter in ``jobsapp.search`` by the server-rendered
web views, so both surfaces share identical parameter semantics.

Supported parameters (all optional, combinable):
    position / q        title contains (case-insensitive)
    location            location contains (case-insensitive)
    category            category id or slug (repeatable)
    company             company id
    type                job type code(s): 1=Full time, 2=Part time, 3=Internship
    workplace_type      on_site | remote | hybrid (repeatable)
    remote              truthy shortcut for workplace_type=remote
    experience_level    entry | mid | senior | lead (repeatable)
    salary_min          keep jobs whose effective max salary is >= value
    salary_max          keep jobs whose effective min salary is <= value
                        (effective values fall back to the legacy ``salary``
                        field when the range fields are empty)
    salary_currency     exact (case-insensitive) currency code
    salary_period       month | year | hour
    tags                tag id or name (repeatable or comma-separated);
                        a job must carry *all* selected tags
    featured            truthy -> featured jobs only
    posted_within       only jobs created within the last N days
    closing_within      only jobs closing within the next N days
    ordering            newest | oldest | deadline | salary_high | salary_low

Invalid values are ignored (``strict = False``) rather than raising.
"""

from datetime import timedelta

import django_filters
from django.db.models import Q
from django.utils import timezone

from .models import (
    ExperienceLevel,
    Job,
    JobStatus,
    JobType,
    SalaryPeriod,
    WorkplaceType,
)

TRUTHY = {"1", "true", "True", "yes", "on"}

# Parameters counted when reporting how many filters are active in the UI.
FILTER_PARAMETERS = (
    "position",
    "q",
    "location",
    "category",
    "company",
    "type",
    "workplace_type",
    "remote",
    "experience_level",
    "salary_min",
    "salary_max",
    "salary_currency",
    "salary_period",
    "tags",
    "featured",
    "posted_within",
    "closing_within",
    "ordering",
)


def open_jobs(qs):
    """Restrict a queryset to publicly visible (published, unexpired) jobs."""
    # the deadline is a day (the form and pages show only the date), so it stays open until that day ends
    return qs.filter(status=JobStatus.PUBLISHED, application_deadline__date__gte=timezone.localdate())


def count_active_filters(params):
    """Number of distinct advanced-search parameters present in the request."""
    excluded = {"position", "q", "location", "category"}
    count = 0
    for name in FILTER_PARAMETERS:
        if name in excluded:
            continue
        values = params.getlist(name) if hasattr(params, "getlist") else [params.get(name)]
        if any(values):
            count += 1
    return count


class JobFilter(django_filters.FilterSet):
    strict = False

    position = django_filters.CharFilter(field_name="title", lookup_expr="icontains")
    q = django_filters.CharFilter(field_name="title", lookup_expr="icontains")
    location = django_filters.CharFilter(field_name="location", lookup_expr="icontains")
    category = django_filters.CharFilter(method="filter_category")
    company = django_filters.NumberFilter(field_name="company_id")
    type = django_filters.MultipleChoiceFilter(field_name="type", choices=JobType.choices)
    workplace_type = django_filters.MultipleChoiceFilter(field_name="workplace_type", choices=WorkplaceType.choices)
    # CharFilter + explicit truthy parsing: django-filter's BooleanFilter
    # widget does not treat "1" as true.
    remote = django_filters.CharFilter(method="filter_remote")
    experience_level = django_filters.MultipleChoiceFilter(
        field_name="experience_level", choices=ExperienceLevel.choices
    )
    salary_min = django_filters.NumberFilter(method="filter_salary_min")
    salary_max = django_filters.NumberFilter(method="filter_salary_max")
    salary_currency = django_filters.CharFilter(field_name="salary_currency", lookup_expr="iexact")
    salary_period = django_filters.ChoiceFilter(field_name="salary_period", choices=SalaryPeriod.choices)
    tags = django_filters.CharFilter(method="filter_tags")
    featured = django_filters.CharFilter(method="filter_featured")
    posted_within = django_filters.NumberFilter(method="filter_posted_within")
    closing_within = django_filters.NumberFilter(method="filter_closing_within")
    # A method filter (rather than OrderingFilter) because our ordering
    # aliases map to multi-field orderings with fixed directions.
    ordering = django_filters.CharFilter(method="filter_ordering")

    ORDERINGS = {
        "newest": ("-created_at", "-id"),
        "oldest": ("created_at", "id"),
        "deadline": ("application_deadline", "id"),
        "salary_high": ("-salary_max", "-salary", "-id"),
        "salary_low": ("salary_min", "salary", "id"),
    }

    def filter_ordering(self, queryset, name, value):
        ordering = self.ORDERINGS.get(value)
        return queryset.order_by(*ordering) if ordering else queryset

    def filter_queryset(self, queryset):
        # Tag joins can otherwise produce duplicate rows.
        return super().filter_queryset(queryset).distinct()

    def _values(self, name):
        if hasattr(self.data, "getlist"):
            return [value for value in self.data.getlist(name) if value not in (None, "")]
        value = self.data.get(name) if hasattr(self.data, "get") else None
        return [value] if value not in (None, "") else []

    def filter_category(self, queryset, name, value):
        category_q = Q()
        for category in self._values("category"):
            if str(category).isdigit():
                category_q |= Q(category_id=category)
            else:
                category_q |= Q(category__slug=category)
        return queryset.filter(category_q) if category_q else queryset

    def filter_remote(self, queryset, name, value):
        if value in TRUTHY and not self._values("workplace_type"):
            return queryset.filter(workplace_type=WorkplaceType.REMOTE)
        return queryset

    def filter_featured(self, queryset, name, value):
        return queryset.filter(is_featured=True) if value in TRUTHY else queryset

    def filter_salary_min(self, queryset, name, value):
        return queryset.filter(Q(salary_max__gte=value) | Q(salary_max__isnull=True, salary__gte=value))

    def filter_salary_max(self, queryset, name, value):
        return queryset.filter(Q(salary_min__lte=value) | Q(salary_min__isnull=True, salary__lte=value))

    def filter_tags(self, queryset, name, value):
        tokens = []
        for raw in self._values("tags"):
            tokens.extend(token.strip() for token in str(raw).split(",") if token.strip())
        for token in tokens:
            if token.isdigit():
                queryset = queryset.filter(tags__id=token)
            else:
                queryset = queryset.filter(tags__name__iexact=token)
        return queryset

    def filter_posted_within(self, queryset, name, value):
        if value and value > 0:
            return queryset.filter(created_at__gte=timezone.now() - timedelta(days=int(value)))
        return queryset

    def filter_closing_within(self, queryset, name, value):
        if value and value > 0:
            return queryset.filter(application_deadline__lte=timezone.now() + timedelta(days=int(value)))
        return queryset

    class Meta:
        model = Job
        fields = list(FILTER_PARAMETERS)

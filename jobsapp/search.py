"""Compatibility adapter: apply ``JobFilter`` (django-filter) to a queryset.

The web views call :func:`filter_jobs`; the REST API uses ``JobFilter``
directly via ``filterset_class``. Both share the implementation in
``jobsapp.filters``.
"""

from .filters import FILTER_PARAMETERS, JobFilter, count_active_filters, open_jobs

__all__ = ["FILTER_PARAMETERS", "JobFilter", "count_active_filters", "filter_jobs", "open_jobs"]


def filter_jobs(qs, params):
    """Apply the advanced search filters (and public-visibility rules)."""
    return JobFilter(params, queryset=open_jobs(qs)).qs.distinct()

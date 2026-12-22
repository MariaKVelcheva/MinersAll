from django.views.generic import TemplateView

from minersAll.common.science_notes import ABOUT_SECTIONS


class HomeView(TemplateView):
    template_name = "common/home.html"


class AboutNumbersView(TemplateView):
    """Background notes that explain no single row of the day page."""

    template_name = "common/about_numbers.html"
    extra_context = {"sections": ABOUT_SECTIONS}


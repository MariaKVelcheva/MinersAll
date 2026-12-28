from django.conf import settings
from django.views.generic import TemplateView

from minersAll.common.science_notes import ABOUT_SECTIONS


class HomeView(TemplateView):
    template_name = "common/home.html"


class AboutNumbersView(TemplateView):
    template_name = "common/about_numbers.html"
    extra_context = {"sections": ABOUT_SECTIONS}


class PrivacyView(TemplateView):
    template_name = "common/privacy.html"
    extra_context = {"contact_email": settings.CONTACT_EMAIL}


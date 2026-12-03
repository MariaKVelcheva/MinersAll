from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, UpdateView

from minersAll.common.science_notes import SCIENCE_NOTES

from .forms import OnboardingForm, SignUpForm


class SignUpView(CreateView):
    form_class = SignUpForm
    template_name = "accounts/signup.html"
    success_url = reverse_lazy("onboarding")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


class LoginUserView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        if not self.request.user.has_complete_profile:
            return reverse("onboarding")
        return super().get_default_redirect_url()


class OnboardingView(LoginRequiredMixin, UpdateView):
    form_class = OnboardingForm
    template_name = "accounts/onboarding.html"
    success_url = reverse_lazy("home")

    def get_object(self, queryset=None):
        return self.request.user

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["notes"] = SCIENCE_NOTES
        return context

    def form_valid(self, form):
        messages.success(self.request, _("Profile saved."))
        return super().form_valid(form)


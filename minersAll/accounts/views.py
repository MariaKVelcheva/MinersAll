from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, UpdateView

from minersAll.accounts.forms import SignUpForm, OnboardingForm


class SignUpView(CreateView):
    form_class = SignUpForm
    template_name = "accounts/signup.html"
    success_url = reverse_lazy("accounts:onboarding")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


class OnboardingView(LoginRequiredMixin, UpdateView):
    form_class = OnboardingForm
    template_name = "accounts/onboarding.html"
    success_url = reverse_lazy("core:home")

    def get_object(self, queryset=None):
        return self.request.user


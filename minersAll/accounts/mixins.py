from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpRequest, HttpResponseBase
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _

from minersAll.accounts.models import HealthUser


class ProfileCompleteRequiredMixin(LoginRequiredMixin):
    def dispatch(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponseBase:
        user = request.user
        if isinstance(user, HealthUser) and not user.has_complete_profile:
            messages.info(
                request,
                _("Complete your profile first, so the numbers can be matched to you."),
            )
            return redirect("onboarding")
        return super().dispatch(request, *args, **kwargs)

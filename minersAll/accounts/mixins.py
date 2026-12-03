from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _


class ProfileCompleteRequiredMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.has_complete_profile:
            messages.info(
                request,
                _("Complete your profile first, so the numbers can be matched to you."),
            )
            return redirect("onboarding")
        return super().dispatch(request, *args, **kwargs)

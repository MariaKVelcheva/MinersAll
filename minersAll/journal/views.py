from __future__ import annotations

from datetime import date, timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from minersAll.accounts.mixins import ProfileCompleteRequiredMixin
from minersAll.accounts.models import HealthUser
from minersAll.journal.forms import FoodLogForm
from minersAll.journal.models import FoodLog
from minersAll.journal.periodic import periodic_table
from minersAll.journal.search import MIN_QUERY_LENGTH, search_foods
from minersAll.journal.summary import daily_summary
from minersAll.nutrients.models import EnergyRequirement, Nutrient

UPDATE_TEMPLATE = "journal/partials/_day_update.html"
RESULTS_TEMPLATE = "journal/partials/_search_results.html"


def _require_health_user(request: HttpRequest) -> HealthUser:
    if not isinstance(request.user, HealthUser):
        raise PermissionDenied("Authenticated HealthUser required.")
    return request.user


def is_htmx(request: HttpRequest) -> bool:
    return request.headers.get("HX-Request") == "true"


def checked_day(day: date | None, *, today: date | None = None) -> date:
    reference_today = today if today is not None else timezone.localdate()
    if day is None:
        return reference_today
    if day > reference_today:
        raise Http404(_("You can't log food for a day that hasn't happened yet."))
    return day


def day_context(user: HealthUser, day: date) -> dict[str, object]:
    logs = list(FoodLog.objects.filter(user=user, eaten_on=day).select_related("food"))
    energy = EnergyRequirement.objects.breakdown_for(user)
    totals = daily_summary(user, day, logs=logs, energy=energy)
    by_kind = {kind: [total for total in totals if total.nutrient.kind == kind] for kind in Nutrient.Kind}
    elements = by_kind[Nutrient.Kind.MINERAL] + by_kind[Nutrient.Kind.VITAMIN]
    macros = by_kind[Nutrient.Kind.MACRONUTRIENT]
    return {
        "day": day,
        "totals": totals,
        "elements": elements,
        "periodic": periodic_table(by_kind[Nutrient.Kind.MINERAL]),
        "vitamins": by_kind[Nutrient.Kind.VITAMIN],
        "macros": macros,
        "energy_eaten": next(iter(by_kind[Nutrient.Kind.ENERGY]), None),
        "energy": energy,
        "any_lower_bound": any(total.lower_bound and total.logged for total in totals),
        "any_below_detection": any(total.below_detection for total in totals),
        "any_missing_data": any(total.missing_data for total in totals),
        "logs": logs,
        "any_no_limit": any(not total.limits for total in elements + macros),
    }


def day_url(day: date, query: str = "") -> str:
    url = reverse("journal_day", args=[day])
    if query:
        url += "?" + urlencode({"q": query})
    return url


def _day_response(
    request: HttpRequest,
    user: HealthUser,
    day: date,
    message: str,
    *,
    query: str = "",
    is_error: bool = False,
) -> HttpResponse:
    if is_htmx(request):
        context = day_context(user, day) | {"status": message, "status_error": is_error}
        return render(request, UPDATE_TEMPLATE, context)
    if is_error:
        messages.error(request, message)
    else:
        messages.success(request, message)
    return redirect(day_url(day, query))


def updated_day_response(
    request: HttpRequest,
    day: date,
    message: str,
    query: str = "",
) -> HttpResponse:
    return _day_response(request, _require_health_user(request), day, message, query=query)


class DayView(ProfileCompleteRequiredMixin, TemplateView):
    template_name = "journal/day.html"

    def get(self, request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        if is_htmx(request) and "q" in request.GET:
            return render(request, RESULTS_TEMPLATE, self.search_context())
        return super().get(request, *args, **kwargs)

    def get_day(self, *, today: date | None = None) -> date:
        raw_day = self.kwargs.get("day")
        day = raw_day if isinstance(raw_day, date) else None
        return checked_day(day, today=today)

    def search_context(self, *, day: date | None = None) -> dict[str, object]:
        query = self.request.GET.get("q", "").strip()
        resolved_day = day if day is not None else self.get_day()
        return {
            "day": resolved_day,
            "query": query,
            "results": search_foods(query),
            "min_query_length": MIN_QUERY_LENGTH,
        }

    def get_context_data(self, **kwargs: object) -> dict[str, object]:
        today = timezone.localdate()
        day = self.get_day(today=today)
        user = _require_health_user(self.request)
        context = super().get_context_data(**kwargs)
        context.update(day_context(user, day))
        context.update(self.search_context(day=day))
        context.update({
            "is_today": day == today,
            "previous_day": day - timedelta(days=1),
            "next_day": day + timedelta(days=1) if day < today else None,
        })
        return context


class AddFoodView(ProfileCompleteRequiredMixin, View):

    def post(self, request: HttpRequest, day: date) -> HttpResponse:
        user = _require_health_user(request)
        resolved_day = checked_day(day)
        query = request.POST.get("q", "").strip()
        form = FoodLogForm(request.POST)

        if not form.is_valid():
            return _day_response(
                request,
                user,
                resolved_day,
                form.first_error_message(),
                query=query,
                is_error=True,
            )

        log = form.save(commit=False)
        log.user = user
        log.eaten_on = resolved_day
        log.save()
        message = _("Added %(grams)s g of %(food)s.") % {"grams": log.grams, "food": log.food}
        return _day_response(request, user, resolved_day, message, query=query)


class RemoveFoodView(ProfileCompleteRequiredMixin, View):

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        user = _require_health_user(request)
        log = get_object_or_404(FoodLog, pk=pk, user=user)
        day = log.eaten_on
        message = _("Removed %(food)s.") % {"food": log.food}
        log.delete()
        return _day_response(request, user, day, message)


from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import TemplateView

from minersAll.accounts.mixins import ProfileCompleteRequiredMixin
from minersAll.journal.forms import FoodLogForm
from minersAll.journal.models import FoodLog
from minersAll.journal.periodic import periodic_table
from minersAll.journal.search import MIN_QUERY_LENGTH, search_foods
from minersAll.journal.summary import daily_summary
from minersAll.nutrients.models import Nutrient, EnergyRequirement

UPDATE_TEMPLATE = "journal/partials/_day_update.html"
RESULTS_TEMPLATE = "journal/partials/_search_results.html"


def is_htmx(request):
    return request.headers.get("HX-Request") == "true"


def checked_day(day):
    today = timezone.localdate()
    if day is None:
        return today
    if day > today:
        raise Http404(_("You can't log food for a day that hasn't happened yet."))
    return day


def day_context(user, day):
    totals = daily_summary(user, day)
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
        "energy": EnergyRequirement.objects.breakdown_for(user),
        "any_lower_bound": any(total.lower_bound and total.logged for total in totals),
        "any_below_detection": any(total.below_detection for total in totals),
        "any_missing_data": any(total.missing_data for total in totals),
        "logs": FoodLog.objects.filter(user=user, eaten_on=day).select_related("food"),
        "any_no_limit": any(not total.limits for total in elements + macros),
    }


def day_url(day, query=""):
    url = reverse("journal_day", args=[day])
    if query:
        url += "?" + urlencode({"q": query})
    return url


def updated_day_response(request, day, message, query=""):
    if is_htmx(request):
        context = day_context(request.user, day) | {"status": message}
        return render(request, UPDATE_TEMPLATE, context)
    messages.success(request, message)
    return redirect(day_url(day, query))


class DayView(ProfileCompleteRequiredMixin, TemplateView):
    template_name = "journal/day.html"

    def get(self, request, *args, **kwargs):
        if is_htmx(request) and "q" in request.GET:
            return render(request, RESULTS_TEMPLATE, self.search_context())
        return super().get(request, *args, **kwargs)

    def get_day(self):
        return checked_day(self.kwargs.get("day"))

    def search_context(self):
        query = self.request.GET.get("q", "").strip()
        return {
            "day": self.get_day(),
            "query": query,
            "results": search_foods(query),
            "min_query_length": MIN_QUERY_LENGTH,
        }

    def get_context_data(self, **kwargs):
        day = self.get_day()
        today = timezone.localdate()
        context = super().get_context_data(**kwargs)
        context.update(day_context(self.request.user, day))
        context.update(self.search_context())
        context.update({
            "is_today": day == today,
            "previous_day": day - timedelta(days=1),
            "next_day": day + timedelta(days=1) if day < today else None,
        })
        return context


class AddFoodView(ProfileCompleteRequiredMixin, View):

    def post(self, request, day):
        day = checked_day(day)
        query = request.POST.get("q", "")
        form = FoodLogForm(request.POST)

        if not form.is_valid():
            message = _("Enter a weight of at least 0.1 g.")
            if is_htmx(request):
                context = day_context(request.user, day) | {"status": message, "status_error": True}
                return render(request, UPDATE_TEMPLATE, context)
            messages.error(request, message)
            return redirect(day_url(day, query))

        log = form.save(commit=False)
        log.user = request.user
        log.eaten_on = day
        log.save()
        message = _("Added %(grams)s g of %(food)s.") % {"grams": log.grams, "food": log.food}
        return updated_day_response(request, day, message, query)


class RemoveFoodView(ProfileCompleteRequiredMixin, View):

    def post(self, request, pk):
        log = get_object_or_404(FoodLog, pk=pk, user=request.user)
        day = log.eaten_on
        message = _("Removed %(food)s.") % {"food": log.food}
        log.delete()
        return updated_day_response(request, day, message)


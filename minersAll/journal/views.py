from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import login
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _, ngettext
from django.views import View
from django.views.generic import TemplateView

from minersAll.accounts.mixins import ProfileCompleteRequiredMixin
from minersAll.common.science_notes import SUMMARY_NOTES
from minersAll.journal.demo import delete_old_demos, create_demo_user
from minersAll.journal.food_details import logged_foods
from minersAll.journal.forms import FoodLogForm, SupplementLogForm
from minersAll.journal.interactions import supplement_interactions
from minersAll.journal.models import FoodLog
from minersAll.journal.periodic import periodic_table
from minersAll.journal.search import MIN_QUERY_LENGTH, search_foods
from minersAll.journal.summary import daily_summary
from minersAll.journal.templatetags.journal_tags import amount
from minersAll.nutrients.models import Nutrient, EnergyRequirement
from minersAll.supplements.models import SupplementLog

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
    logs = FoodLog.objects.filter(user=user, eaten_on=day).select_related("food")
    by_kind = {kind: [total for total in totals if total.nutrient.kind == kind] for kind in Nutrient.Kind}
    elements = by_kind[Nutrient.Kind.MINERAL] + by_kind[Nutrient.Kind.VITAMIN]
    macros = by_kind[Nutrient.Kind.MACRONUTRIENT]
    return {
        "day": day,
        "totals": totals,
        "elements": elements,
        "periodic": periodic_table(by_kind[Nutrient.Kind.MINERAL]),
        "water_vitamins": [total for total in by_kind[Nutrient.Kind.VITAMIN] if not total.nutrient.is_fat_soluble],
        "fat_vitamins": [total for total in by_kind[Nutrient.Kind.VITAMIN] if total.nutrient.is_fat_soluble],
        "macros": macros,
        "energy_eaten": next(iter(by_kind[Nutrient.Kind.ENERGY]), None),
        "energy": EnergyRequirement.objects.breakdown_for(user, on=day),
        "any_lower_bound": any(total.lower_bound and total.logged for total in totals),
        "any_below_detection": any(total.below_detection for total in totals),
        "any_missing_data": any(total.missing_data for total in totals),
        "logged_foods": logged_foods(logs, totals),
        "supplement_logs": SupplementLog.objects.filter(user=user, taken_on=day).select_related("product"),
        "supplement_interactions": supplement_interactions(totals),
        "supplement_form": SupplementLogForm(user=user),
        "can_repeat_supplements": SupplementLog.objects.filter(user=user, taken_on=day - timedelta(days=1)).exists(),
        "any_no_limit": any(not total.limits for total in elements + macros),
        "summary_notes": SUMMARY_NOTES,
    }


def day_url(day, query=""):
    url = reverse("journal_day", args=[day])
    if query:
        url += "?" + urlencode({"q": query})
    return url


def updated_day_response(request, day, message, query="", **extra):
    if is_htmx(request):
        context = day_context(request.user, day) | {"status": message} | extra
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
            message = _("Enter a weight between 0.1 and 99,999.9 g.")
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
        # added_log closes the search and marks the new line in the log.
        return updated_day_response(request, day, message, query, added_log=log.pk)


class RemoveFoodView(ProfileCompleteRequiredMixin, View):

    def post(self, request, pk):
        log = get_object_or_404(FoodLog, pk=pk, user=request.user)
        day = log.eaten_on
        message = _("Removed %(food)s.") % {"food": log.food}
        log.delete()
        return updated_day_response(request, day, message)


class AddSupplementView(ProfileCompleteRequiredMixin, View):

    def post(self, request, day):
        day = checked_day(day)
        form = SupplementLogForm(request.POST, user=request.user)

        if not form.is_valid():
            message = _("Choose one of your products and an amount of at least 0.01.")
            if is_htmx(request):
                context = day_context(request.user, day) | {"status": message, "status_error": True}
                return render(request, UPDATE_TEMPLATE, context)
            messages.error(request, message)
            return redirect(day_url(day))

        log = form.save(commit=False)
        log.user = request.user
        log.taken_on = day
        log.save()
        message = _("Added %(units)s × %(product)s.") % {"units": amount(log.units), "product": log.product}
        return updated_day_response(request, day, message)


class RemoveSupplementView(ProfileCompleteRequiredMixin, View):

    def post(self, request, pk):
        log = get_object_or_404(SupplementLog, pk=pk, user=request.user)
        day = log.taken_on
        message = _("Removed %(product)s.") % {"product": log.product}
        log.delete()
        return updated_day_response(request, day, message)


class RepeatSupplementsView(ProfileCompleteRequiredMixin, View):
    """Copy the day before's supplements, skipping products already logged."""

    def post(self, request, day):
        day = checked_day(day)
        already = SupplementLog.objects.filter(user=request.user, taken_on=day).values("product")
        previous = SupplementLog.objects.filter(
            user=request.user, taken_on=day - timedelta(days=1),
        ).exclude(product__in=already)
        copies = SupplementLog.objects.bulk_create(
            SupplementLog(user=request.user, product_id=log.product_id, units=log.units, taken_on=day)
            for log in previous
        )
        if copies:
            message = ngettext(
                "Added %(count)s supplement from the day before.",
                "Added %(count)s supplements from the day before.",
                len(copies),
            ) % {"count": len(copies)}
        else:
            message = _("Everything from the day before is already logged.")
        return updated_day_response(request, day, message)


class StartDemoView(View):
    """Opens a new temporary account, already filled. POST only: it writes data."""

    http_method_names = ["post"]

    def post(self, request):
        if not request.user.is_authenticated:
            delete_old_demos()
            login(request, create_demo_user())
        return redirect("journal")


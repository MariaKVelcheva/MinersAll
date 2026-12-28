from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.middleware import SessionMiddleware
from django.db import IntegrityError
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views import View

from minersAll.accounts.forms import OnboardingForm
from minersAll.accounts.mixins import ProfileCompleteRequiredMixin
from minersAll.accounts.models import Condition, HealthUser, MAX_EXTRA_ENERGY_KCAL

PASSWORD = "Graphite-Chalk-26"


def years_ago(years, days=0):
    today = date.today()
    try:
        birthday = today.replace(year=today.year - years)
    except ValueError:
        birthday = today.replace(year=today.year - years, day=28)
    return birthday + timedelta(days=days)


def make_user(username="kiara", complete=False):
    profile = {}
    if complete:
        profile = {
            "date_of_birth": date(1992, 5, 5),
            "sex": "F",
            "activity_level": "moderate",
        }
    return HealthUser.objects.create_user(username, f"{username}@example.com", PASSWORD, **profile)


class HealthUserModelTests(TestCase):

    def test_age_counts_a_birthday_that_is_today(self):
        user = HealthUser(date_of_birth=years_ago(16))
        self.assertEqual(user.age, 16)

    def test_age_does_not_count_a_birthday_that_is_tomorrow(self):
        user = HealthUser(date_of_birth=years_ago(16, days=1))
        self.assertEqual(user.age, 15)

    def test_age_is_none_without_date_of_birth(self):
        self.assertIsNone(HealthUser().age)

    def test_age_on_a_past_day_is_the_age_then(self):
        user = HealthUser(date_of_birth=date(2000, 6, 15))
        self.assertEqual(user.age_on(date(2026, 6, 14)), 25)
        self.assertEqual(user.age_on(date(2026, 6, 15)), 26)

    def test_age_on_is_none_without_date_of_birth(self):
        self.assertIsNone(HealthUser().age_on(date(2026, 1, 1)))

    def test_profile_is_complete_with_all_three_fields(self):
        user = HealthUser(date_of_birth=date(1992, 5, 5), sex="F", activity_level="moderate")
        self.assertTrue(user.has_complete_profile)

    def test_profile_is_incomplete_if_any_field_is_missing(self):
        for missing in ("date_of_birth", "sex", "activity_level"):
            with self.subTest(missing=missing):
                profile = {"date_of_birth": date(1992, 5, 5), "sex": "F", "activity_level": "moderate"}
                profile[missing] = None if missing == "date_of_birth" else ""
                self.assertFalse(HealthUser(**profile).has_complete_profile)

    def test_extra_energy_defaults_to_zero(self):
        self.assertEqual(make_user().extra_energy_kcal, 0)

    def test_database_refuses_extra_energy_above_the_maximum(self):
        user = make_user()
        user.extra_energy_kcal = MAX_EXTRA_ENERGY_KCAL + 1
        with self.assertRaises(IntegrityError):
            user.save()

    def test_activity_level_maps_to_efsa_pal(self):
        self.assertEqual(HealthUser(activity_level="moderate").physical_activity_level, Decimal("1.6"))
        self.assertIsNone(HealthUser().physical_activity_level)


class ConditionSeedTests(TestCase):

    def test_life_stages_are_seeded_for_women(self):
        codes = set(Condition.objects.filter(sex="F").values_list("code", flat=True))
        self.assertEqual(
            codes,
            {Condition.PREGNANT, Condition.BREASTFEEDING, Condition.POSTMENOPAUSAL},
        )


class OnboardingFormTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()
        cls.pregnant = Condition.objects.get(code=Condition.PREGNANT)
        cls.breastfeeding = Condition.objects.get(code=Condition.BREASTFEEDING)
        cls.postmenopausal = Condition.objects.get(code=Condition.POSTMENOPAUSAL)

    def make_form(self, **overrides):
        data = {
            "date_of_birth": years_ago(30).isoformat(),
            "sex": "F",
            "activity_level": "moderate",
            "conditions": [],
            "unit_preference": "metric",
            "consent": "on",
        }
        data.update(overrides)
        return OnboardingForm(data=data, instance=self.user)

    def test_valid_profile_is_accepted(self):
        form = self.make_form(conditions=[self.pregnant.pk])
        self.assertTrue(form.is_valid(), form.errors)

    def test_required_fields_are_enforced(self):
        for field in ("date_of_birth", "sex", "activity_level"):
            with self.subTest(field=field):
                form = self.make_form(**{field: ""})
                self.assertIn(field, form.errors)

    def test_exactly_minimum_age_is_accepted(self):
        form = self.make_form(date_of_birth=years_ago(OnboardingForm.MIN_AGE).isoformat())
        self.assertTrue(form.is_valid(), form.errors)

    def test_younger_than_minimum_age_is_rejected(self):
        form = self.make_form(date_of_birth=years_ago(OnboardingForm.MIN_AGE, days=1).isoformat())
        self.assertIn("date_of_birth", form.errors)

    def test_future_date_of_birth_is_rejected(self):
        tomorrow = date.today() + timedelta(days=1)
        form = self.make_form(date_of_birth=tomorrow.isoformat())
        self.assertIn("date_of_birth", form.errors)

    def test_female_life_stage_is_rejected_for_men(self):
        form = self.make_form(sex="M", conditions=[self.pregnant.pk])
        self.assertIn("conditions", form.errors)

    def test_postmenopausal_cannot_be_combined_with_breastfeeding(self):
        form = self.make_form(conditions=[self.postmenopausal.pk, self.breastfeeding.pk])
        self.assertIn("conditions", form.errors)

    def test_pregnant_and_breastfeeding_can_be_combined(self):
        form = self.make_form(conditions=[self.pregnant.pk, self.breastfeeding.pk])
        self.assertTrue(form.is_valid(), form.errors)

    def test_extra_energy_is_optional_and_empty_means_zero(self):
        form = self.make_form(extra_energy_kcal="")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["extra_energy_kcal"], 0)

    def test_extra_energy_up_to_the_maximum_is_accepted(self):
        form = self.make_form(extra_energy_kcal=str(MAX_EXTRA_ENERGY_KCAL))
        self.assertTrue(form.is_valid(), form.errors)

    def test_extra_energy_cannot_be_negative_or_above_the_maximum(self):
        for value in ("-100", str(MAX_EXTRA_ENERGY_KCAL + 1)):
            with self.subTest(value=value):
                self.assertIn("extra_energy_kcal", self.make_form(extra_energy_kcal=value).errors)


class AccountViewTests(TestCase):

    def test_signup_logs_in_and_continues_to_onboarding(self):
        response = self.client.post(reverse("signup"), {
            "username": "kiara",
            "email": "kiara@example.com",
            "password1": PASSWORD,
            "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse("onboarding"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), HealthUser.objects.get().pk)

    def test_login_with_incomplete_profile_goes_to_onboarding(self):
        make_user()
        response = self.client.post(reverse("login"), {"username": "kiara", "password": PASSWORD})
        self.assertRedirects(response, reverse("onboarding"))

    def test_login_with_complete_profile_goes_home(self):
        make_user(complete=True)
        response = self.client.post(reverse("login"), {"username": "kiara", "password": PASSWORD})
        self.assertRedirects(response, reverse("home"))

    def test_onboarding_sends_visitors_to_login(self):
        url = reverse("onboarding")
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('login')}?next={url}")

    def test_onboarding_saves_the_profile(self):
        user = make_user()
        self.client.force_login(user)
        response = self.client.post(reverse("onboarding"), {
            "date_of_birth": "1992-05-05",
            "sex": "F",
            "activity_level": "moderate",
            "unit_preference": "metric",
            "consent": "on",
        })
        self.assertRedirects(response, reverse("home"))
        user.refresh_from_db()
        self.assertTrue(user.has_complete_profile)
        self.assertIsNotNone(user.health_data_consent_at)


class ProfileCompleteRequiredMixinTests(TestCase):

    class ProtectedView(ProfileCompleteRequiredMixin, View):
        def get(self, request):
            return HttpResponse("secret")

    def get(self, user):
        request = RequestFactory().get("/protected/")
        SessionMiddleware(lambda request: None).process_request(request)
        request._messages = FallbackStorage(request)
        request.user = user
        return self.ProtectedView.as_view()(request)

    def test_visitor_is_sent_to_login(self):
        response = self.get(AnonymousUser())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_incomplete_profile_is_sent_to_onboarding(self):
        response = self.get(make_user())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("onboarding"))

    def test_complete_profile_gets_the_page(self):
        response = self.get(make_user(complete=True))
        self.assertEqual(response.status_code, 200)


class ConsentTests(TestCase):

    DATA = {
        "date_of_birth": "1992-05-05",
        "sex": "F",
        "activity_level": "moderate",
        "unit_preference": "metric",
    }

    def test_profile_is_not_saved_without_consent(self):
        user = make_user()
        self.client.force_login(user)
        response = self.client.post(reverse("onboarding"), self.DATA)
        self.assertIn("consent", response.context["form"].errors)
        user.refresh_from_db()
        self.assertFalse(user.has_complete_profile)
        self.assertIsNone(user.health_data_consent_at)

    def test_consent_is_asked_once_and_its_date_is_kept(self):
        user = make_user()
        self.client.force_login(user)
        self.client.post(reverse("onboarding"), {**self.DATA, "consent": "on"})
        user.refresh_from_db()
        first = user.health_data_consent_at

        self.assertNotIn("consent", self.client.get(reverse("onboarding")).context["form"].fields)
        self.client.post(reverse("onboarding"), self.DATA)
        user.refresh_from_db()
        self.assertEqual(user.health_data_consent_at, first)


class DeleteAccountTests(TestCase):

    def test_visitors_are_sent_to_login(self):
        url = reverse("delete_account")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_opening_the_page_deletes_nothing(self):
        self.client.force_login(make_user())
        self.assertEqual(self.client.get(reverse("delete_account")).status_code, 200)
        self.assertEqual(HealthUser.objects.count(), 1)

    def test_a_wrong_password_deletes_nothing(self):
        self.client.force_login(make_user())
        response = self.client.post(reverse("delete_account"), {"password": "wrong"})
        self.assertIn("password", response.context["form"].errors)
        self.assertEqual(HealthUser.objects.count(), 1)

    def test_the_right_password_deletes_only_this_user_and_logs_out(self):
        other = make_user("other")
        self.client.force_login(make_user())
        response = self.client.post(reverse("delete_account"), {"password": PASSWORD})
        self.assertRedirects(response, reverse("home"))
        self.assertEqual(list(HealthUser.objects.all()), [other])
        self.assertNotIn("_auth_user_id", self.client.session)

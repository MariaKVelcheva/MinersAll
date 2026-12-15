from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

MAX_EXTRA_ENERGY_KCAL = 1000


def calculate_age(date_of_birth: date, on_date: date | None = None) -> int:
    """Return whole completed years between date_of_birth and on_date (local date by default)."""
    reference_date = on_date if on_date is not None else timezone.localdate()
    had_birthday = (reference_date.month, reference_date.day) >= (
        date_of_birth.month,
        date_of_birth.day,
    )
    return reference_date.year - date_of_birth.year - (0 if had_birthday else 1)


class Sex(models.TextChoices):
    FEMALE = "F", _("Female")
    MALE = "M", _("Male")


class Condition(models.Model):
    PREGNANT = "pregnant"
    BREASTFEEDING = "breastfeeding"
    POSTMENOPAUSAL = "postmenopausal"

    code = models.SlugField(
        _("code"),
        max_length=30,
        unique=True,
        help_text=_("Fixed identifier used by the code and seed data. Never change it."),
    )
    name = models.CharField(_("name"), max_length=100, unique=True)
    description = models.TextField(_("description"), blank=True)
    sex = models.CharField(
        _("applies to"),
        max_length=1,
        choices=Sex.choices,
        blank=True,
        help_text=_("Leave empty if the condition can apply to anyone."),
    )

    class Meta:
        ordering = ["name"]
        verbose_name = _("condition")
        verbose_name_plural = _("conditions")

    def __str__(self) -> str:
        return self.name


class HealthUser(AbstractUser):

    class ActivityLevel(models.TextChoices):
        SEDENTARY = "sedentary", _("Sedentary:"
                                   " mostly sitting (desk job, driving, studying)."
                                   " Little walking, no regular exercise.")
        MODERATE = "moderate", _("Moderately active:"
                                 " about 30–60 minutes of moderate activity a day"
                                 " (brisk walking, cycling, active housework),"
                                 " or a job where you stand most of the day.")
        ACTIVE = "active", _("Active: "
                             "about 1–2 hours of moderate activity a day, or a physically demanding job"
                             " (e.g. waiter, nurse), or sport several times a week.")
        VERY_ACTIVE = "very_active", _("Very active:"
                                       " More than 2 hours of activity a day, heavy physical work (e.g. construction), "
                                       "or intense daily training.")

    PAL_VALUES = {
        ActivityLevel.SEDENTARY: Decimal("1.4"),
        ActivityLevel.MODERATE: Decimal("1.6"),
        ActivityLevel.ACTIVE: Decimal("1.8"),
        ActivityLevel.VERY_ACTIVE: Decimal("2.0"),
    }

    class UnitPreference(models.TextChoices):
        METRIC = "metric", _("Metric (g, kg, ml)")
        IMPERIAL = "imperial", _("Imperial (oz, lb, fl oz)")

    first_name = None
    last_name = None

    email = models.EmailField(_("email address"), unique=True)

    date_of_birth = models.DateField(_("date of birth"), null=True, blank=True)

    sex = models.CharField(
        _("biological sex"),
        max_length=1,
        choices=Sex.choices,
        blank=True,
        help_text=_("Official nutrient reference values differ by biological sex."),
    )

    activity_level = models.CharField(
        _("activity level"),
        max_length=20,
        choices=ActivityLevel.choices,
        blank=True,
        help_text=_("If you're unsure between two levels, choose the lower one."),
    )

    unit_preference = models.CharField(
        _("unit preference"),
        max_length=10,
        choices=UnitPreference.choices,
        default=UnitPreference.METRIC,
    )

    conditions = models.ManyToManyField(
        Condition,
        verbose_name=_("conditions"),
        blank=True,
        related_name="users",
    )

    extra_energy_kcal = models.PositiveSmallIntegerField(
        _("extra energy (kcal per day)"),
        default=0,
        validators=[MaxValueValidator(MAX_EXTRA_ENERGY_KCAL)],
        help_text=_(
            "Optional. Only if you know you use more energy than your activity level "
            "suggests. It raises your thiamin and niacin targets only (and fibre under 18). "
            "Leave 0 if unsure."
        ),
    )

    show_high_gi_warnings = models.BooleanField(
        _("show warnings for high glycemic index foods"),
        default=False,
        help_text=_(
            "Useful if you have diabetes or prediabetes, "
            "or want to limit blood sugar spikes."
        ),
    )

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(extra_energy_kcal__lte=MAX_EXTRA_ENERGY_KCAL),
                name="accounts_healthuser_extra_energy_at_most_1000",
            ),
        ]

    def __str__(self) -> str:
        return self.username

    def get_full_name(self) -> str:
        return self.username

    def get_short_name(self) -> str:
        return self.username

    @property
    def age(self) -> int | None:
        if not self.date_of_birth:
            return None
        return calculate_age(self.date_of_birth)

    @property
    def physical_activity_level(self) -> Decimal | None:
        return self.PAL_VALUES.get(self.activity_level)

    @property
    def has_complete_profile(self) -> bool:
        return bool(self.date_of_birth and self.sex and self.activity_level)

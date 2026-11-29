from datetime import date

from django.contrib.auth.models import AbstractUser
from django.db import models


class Condition(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class HealthUser(AbstractUser):

    class Sex(models.TextChoices):
        FEMALE = "F", "Female"
        MALE = "M", "Male"

    class ActivityLevel(models.TextChoices):
        SEDENTARY = "sedentary", "Sedentary"
        LIGHT = "light", "Lightly active"
        MODERATE = "moderate", "Moderately active"
        ACTIVE = "active", "Active"
        VERY_ACTIVE = "very_active", "Very active"

    class UnitPreference(models.TextChoices):
        METRIC = "metric", "Metric (g, kg, ml)"
        IMPERIAL = "imperial", "Imperial (oz, lb, fl oz)"

    first_name = None
    last_name = None

    email = models.EmailField(unique=True)

    date_of_birth = models.DateField(null=True, blank=True)
    sex = models.CharField(
        "biological sex",
        max_length=1,
        choices=Sex.choices,
        blank=True,
        help_text="Official nutrient reference values differ by biological sex.",
    )
    activity_level = models.CharField(
        max_length=20,
        choices=ActivityLevel.choices,
        blank=True,
    )
    unit_preference = models.CharField(
        max_length=10,
        choices=UnitPreference.choices,
        default=UnitPreference.METRIC,
    )
    conditions = models.ManyToManyField(
        Condition,
        blank=True,
        related_name="users",
    )

    def __str__(self):
        return self.username

    def get_full_name(self):
        return self.username

    def get_short_name(self):
        return self.username

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = date.today()
        had_birthday = (today.month, today.day) >= (
            self.date_of_birth.month,
            self.date_of_birth.day,
        )
        return today.year - self.date_of_birth.year - (0 if had_birthday else 1)

    @property
    def has_complete_profile(self):
        return bool(self.date_of_birth and self.sex and self.activity_level)


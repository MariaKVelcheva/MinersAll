from __future__ import annotations

from django.db import models
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


def resolve_localized_name(name_en: str, name_fr: str) -> str:
    """Return the French name when French is active and available, else English."""
    language = get_language() or ""
    if language.startswith("fr") and name_fr:
        return name_fr
    return name_en


class FoodGroup(models.Model):
    code = models.CharField(_("CIQUAL code"), max_length=10, unique=True)
    name_fr = models.CharField(_("name (French)"), max_length=150, blank=True)
    name_en = models.CharField(_("name (English)"), max_length=150)
    parent = models.ForeignKey(
        "self",
        verbose_name=_("parent group"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )

    class Meta:
        ordering = ["code"]
        verbose_name = _("food group")
        verbose_name_plural = _("food groups")

    def __str__(self) -> str:
        return self.name

    @property
    def name(self) -> str:
        return resolve_localized_name(self.name_en, self.name_fr)


class Food(models.Model):
    ciqual_code = models.PositiveIntegerField(_("CIQUAL code"), unique=True)
    name_fr = models.CharField(_("name (French)"), max_length=255, blank=True)
    name_en = models.CharField(_("name (English)"), max_length=255)
    group = models.ForeignKey(
        FoodGroup,
        verbose_name=_("group"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="foods",
    )

    class Meta:
        ordering = ["name_en"]
        verbose_name = _("food")
        verbose_name_plural = _("foods")

    def __str__(self) -> str:
        return self.name

    @property
    def name(self) -> str:
        return resolve_localized_name(self.name_en, self.name_fr)


class FoodNutrient(models.Model):

    class Qualifier(models.TextChoices):
        EXACT = "exact", _("Measured value")
        LESS_THAN = "less_than", _("Below the detection limit")
        TRACES = "traces", _("Traces")

    food = models.ForeignKey(
        Food,
        verbose_name=_("food"),
        on_delete=models.CASCADE,
        related_name="nutrients",
    )
    nutrient = models.ForeignKey(
        "nutrients.Nutrient",
        verbose_name=_("nutrient"),
        on_delete=models.PROTECT,
        related_name="food_values",
    )
    amount_per_100g = models.DecimalField(
        _("amount per 100 g"),
        max_digits=12,
        decimal_places=6,
        null=True,
        blank=True,
        help_text=_("For “less than” values, the limit itself. Empty for traces."),
    )
    qualifier = models.CharField(
        _("qualifier"),
        max_length=10,
        choices=Qualifier.choices,
        default=Qualifier.EXACT,
    )

    class Meta:
        verbose_name = _("food nutrient value")
        verbose_name_plural = _("food nutrient values")
        constraints = [
            models.UniqueConstraint(
                fields=["food", "nutrient"],
                name="foods_one_value_per_food_and_nutrient",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.food}: {self.nutrient} {self.amount_per_100g}"


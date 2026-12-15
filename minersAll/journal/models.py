from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class FoodLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("user"),
        on_delete=models.CASCADE,
        related_name="food_logs",
    )
    food = models.ForeignKey(
        "foods.Food",
        verbose_name=_("food"),
        on_delete=models.PROTECT,
        related_name="logs",
    )
    grams = models.DecimalField(
        _("grams"),
        max_digits=6,
        decimal_places=1,
        validators=[MinValueValidator(Decimal("0.1"))],
    )
    eaten_on = models.DateField(_("eaten on"), default=timezone.localdate)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-eaten_on", "-created_at"]
        verbose_name = _("food log")
        verbose_name_plural = _("food logs")
        indexes = [
            models.Index(fields=["user", "eaten_on"], name="journal_log_user_day_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(grams__gt=0),
                name="journal_foodlog_grams_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} – {self.grams} g {self.food} ({self.eaten_on})"
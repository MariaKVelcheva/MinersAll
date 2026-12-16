from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from minersAll.nutrients.models import Nutrient


class ProductQuerySet(models.QuerySet):
    def visible_to(self, user):
        """The user's own products and every imported one, never another user's."""
        return self.filter(Q(owner=user) | Q(owner__isnull=True))


class Product(models.Model):

    class Source(models.TextChoices):
        USER = "user", _("Added by a user")
        COMPLALIM = "complalim", _("Compl'Alim (products declared in France)")
        DSLD = "dsld", _("NIH Dietary Supplement Label Database (US)")

    class DoseUnit(models.TextChoices):
        TABLET = "tablet", _("tablet")
        CAPSULE = "capsule", _("capsule")
        SOFTGEL = "softgel", _("softgel")
        GUMMY = "gummy", _("gummy")
        DROP = "drop", _("drop")
        SPRAY = "spray", _("spray")
        ML = "ml", _("ml")
        SCOOP = "scoop", _("scoop")
        SACHET = "sachet", _("sachet")
        AMPOULE = "ampoule", _("ampoule")

    name = models.CharField(_("name"), max_length=200)
    brand = models.CharField(_("brand"), max_length=200, blank=True)
    dose_unit = models.CharField(_("dose unit"), max_length=10, choices=DoseUnit.choices)
    source = models.CharField(_("source"), max_length=10, choices=Source.choices, default=Source.USER)
    external_id = models.CharField(
        _("external ID"),
        max_length=50,
        blank=True,
        help_text=_("The product's ID in the database it was imported from."),
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("owner"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="supplement_products",
        help_text=_("The user who added the product. Empty for imported products."),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["name", "brand"]
        verbose_name = _("supplement product")
        verbose_name_plural = _("supplement products")
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(source="user", owner__isnull=False, external_id="")
                    | (~Q(source="user") & Q(owner__isnull=True) & ~Q(external_id=""))
                ),
                name="supplements_product_owner_matches_source",
            ),
            models.UniqueConstraint(
                fields=["source", "external_id"],
                condition=~Q(source="user"),
                name="supplements_product_unique_import",
            ),
        ]

    def __str__(self):
        return f"{self.brand} {self.name}".strip()


class ProductIngredient(models.Model):
    """One line of the label: an amount per dose unit, exactly as printed."""

    product = models.ForeignKey(
        Product,
        verbose_name=_("product"),
        on_delete=models.CASCADE,
        related_name="ingredients",
    )
    nutrient = models.ForeignKey(
        "nutrients.Nutrient",
        verbose_name=_("nutrient"),
        on_delete=models.PROTECT,
        related_name="+",
    )
    form = models.ForeignKey(
        "nutrients.NutrientForm",
        verbose_name=_("form"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        help_text=_("Only for nutrients whose rules depend on the form (folate, niacin, vitamin A)."),
    )
    amount_per_unit = models.DecimalField(
        _("amount per dose unit"),
        max_digits=10,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
        help_text=_("As printed on the label: µg of folic acid, not µg DFE."),
    )

    class Meta:
        ordering = ["nutrient", "form"]
        verbose_name = _("ingredient")
        verbose_name_plural = _("ingredients")
        constraints = [
            models.CheckConstraint(
                condition=Q(amount_per_unit__gt=0),
                name="supplements_ingredient_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["product", "nutrient", "form"],
                nulls_distinct=False,
                name="supplements_ingredient_unique_per_product",
            ),
        ]

    def __str__(self):
        return f"{self.form or self.nutrient}: {self.amount_per_unit}"

    def clean(self):
        nutrient = self.nutrient if self.nutrient_id else None
        if nutrient is None:
            return
        if nutrient.kind == Nutrient.Kind.ENERGY or nutrient.component_of_id is not None:
            raise ValidationError({"nutrient": _("This nutrient can't be added to a product.")})
        has_forms = nutrient.forms.exists()
        if self.form_id is not None and self.form.nutrient_id != nutrient.id:
            raise ValidationError({"form": _("This form belongs to another nutrient.")})
        if has_forms and self.form_id is None:
            raise ValidationError({"form": _("Choose the form shown on the label.")})

    @property
    def amount_in_nutrient_unit(self):
        """The label amount converted to the nutrient's unit (µg folic acid to µg DFE)."""
        if self.form is None:
            return self.amount_per_unit
        return self.amount_per_unit * self.form.factor


class SupplementLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("user"),
        on_delete=models.CASCADE,
        related_name="supplement_logs",
    )

    product = models.ForeignKey(
        Product,
        verbose_name=_("product"),
        on_delete=models.RESTRICT,
        related_name="logs",
    )

    units = models.DecimalField(
        _("units"),
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text=_("How many dose units: 2 tablets, 0.5 scoop."),
    )
    taken_on = models.DateField(_("taken on"), default=timezone.localdate)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        ordering = ["-taken_on", "-created_at"]
        verbose_name = _("supplement log")
        verbose_name_plural = _("supplement logs")
        indexes = [
            models.Index(fields=["user", "taken_on"], name="supplements_log_user_day_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(units__gt=0),
                name="supplements_log_units_positive",
            ),
        ]

    def __str__(self):
        return f"{self.user} – {self.units} {self.product.get_dose_unit_display()} {self.product} ({self.taken_on})"

    def clean(self):
        if self.product_id is None or self.user_id is None:
            return
        if self.product.owner_id not in (None, self.user_id):
            raise ValidationError({"product": _("This product belongs to another user.")})


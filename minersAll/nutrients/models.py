from decimal import Decimal

from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

from minersAll.accounts.models import Sex
from minersAll.nutrients.querysets import (PopulationQuerySet, ConditionalQuerySet,
                                           RequirementQuerySet, UpperLimitQuerySet, EnergyQuerySet)


class Source(models.Model):
    title = models.CharField(_("title"), max_length=255)
    year = models.PositiveSmallIntegerField(_("year"))
    url = models.URLField(_("URL"))

    class Meta:
        ordering = ["title"]
        verbose_name = _("source")
        verbose_name_plural = _("sources")
        constraints = [
            # The same paper under a second link (EFSA page vs DOI) would
            # otherwise slip past get_or_create(url=...) in the seeds.
            models.UniqueConstraint(fields=["title", "year"], name="nutrients_source_one_per_title_and_year"),
        ]

    def __str__(self):
        return f"{self.title} ({self.year})"


class Nutrient(models.Model):

    class Kind(models.TextChoices):
        MINERAL = "mineral", _("Mineral")
        VITAMIN = "vitamin", _("Vitamin")
        MACRONUTRIENT = "macro", _("Macronutrient")
        ENERGY = "energy", _("Energy")

    class Unit(models.TextChoices):
        MG = "mg", _("mg")
        UG = "ug", _("µg")
        MG_NE = "mg_ne", _("mg NE (niacin equivalents)")
        UG_RE = "ug_re", _("µg RE (retinol equivalents)")
        UG_DFE = "ug_dfe", _("µg DFE (dietary folate equivalents)")
        G = "g", _("g")
        KJ = "kj", _("kJ")

    SHORT_UNITS = {
        Unit.MG: "mg", Unit.UG: "µg", Unit.MG_NE: "mg NE", Unit.UG_RE: "µg RE", Unit.UG_DFE: "µg DFE",
        Unit.G: "g", Unit.KJ: "kJ",
    }
    BASE_UNITS = {
        Unit.MG: "mg", Unit.UG: "µg", Unit.MG_NE: "mg", Unit.UG_RE: "µg", Unit.UG_DFE: "µg",
        Unit.G: "g", Unit.KJ: "kJ",
    }

    code = models.SlugField(
        _("code"),
        max_length=30,
        unique=True,
        help_text=_("Fixed identifier used by the code and seed data. Never change it."),
    )
    name = models.CharField(_("name"), max_length=100, unique=True)
    symbol = models.CharField(
        _("symbol"),
        max_length=4,
        help_text=_("Shown on the element tile, e.g. Fe or B1."),
    )
    kind = models.CharField(_("kind"), max_length=10, choices=Kind.choices)
    unit = models.CharField(_("unit"), max_length=10, choices=Unit.choices)
    atomic_number = models.PositiveSmallIntegerField(
        _("atomic number"),
        null=True,
        blank=True,
        unique=True,
        help_text=_("Minerals only."),
    )
    display_order = models.PositiveSmallIntegerField(_("display order"), default=0)

    component_of = models.ForeignKey(
        "self",
        verbose_name=_("component of"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="components",
        help_text=_(
            "Part of another nutrient, tracked only to check a limit "
            "(e.g. retinol in vitamin A). Never shown on its own."
        ),
    )

    # Vitamins that dissolve in fat (retinol is part of vitamin A). Every other
    # vitamin dissolves in water. A fixed fact of chemistry, so not a field.
    FAT_SOLUBLE = frozenset({"vitamin_a", "retinol", "vitamin_d", "vitamin_e", "vitamin_k"})

    class Meta:
        ordering = ["kind", "display_order", "name"]
        verbose_name = _("nutrient")
        verbose_name_plural = _("nutrients")

    def __str__(self):
        return self.name


    @property
    def short_unit(self):
        return self.SHORT_UNITS[self.unit]

    @property
    def base_unit(self):
        return self.BASE_UNITS[self.unit]

    @property
    def is_fat_soluble(self):
        return self.code in self.FAT_SOLUBLE


class NutrientForm(models.Model):
    """A form of a nutrient that follows its own rules: it counts toward the
    total with its own factor (folic acid), falls under its own limit
    (nicotinic acid), or also counts toward a hidden component (preformed
    vitamin A toward retinol). Only forms where EFSA's rules differ exist."""

    nutrient = models.ForeignKey(
        Nutrient,
        verbose_name=_("nutrient"),
        on_delete=models.CASCADE,
        related_name="forms",
    )
    code = models.SlugField(
        _("code"),
        max_length=40,
        unique=True,
        help_text=_("Fixed identifier used by the code and seed data. Never change it."),
    )
    name = models.CharField(_("name"), max_length=100)
    factor = models.DecimalField(
        _("factor"),
        max_digits=5,
        decimal_places=3,
        help_text=_("Amount on the label × factor = amount in the nutrient's unit (1.7 for folic acid in µg DFE)."),
    )
    component = models.ForeignKey(
        Nutrient,
        verbose_name=_("also counts toward"),
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name="+",
        help_text=_("A hidden component this form is part of (retinol for preformed vitamin A)."),
    )
    source = models.ForeignKey(
        Source,
        verbose_name=_("source"),
        on_delete=models.PROTECT,
        related_name="nutrientform_rows",
    )

    class Meta:
        ordering = ["nutrient", "code"]
        verbose_name = _("nutrient form")
        verbose_name_plural = _("nutrient forms")
        constraints = [
            models.CheckConstraint(
                condition=Q(factor__gt=0),
                name="nutrients_nutrientform_factor_positive",
            ),
        ]

    def __str__(self):
        return self.name


class PopulationGroup(models.Model):
    sex = models.CharField(
        _("sex"),
        max_length=1,
        choices=Sex.choices,
        blank=True,
        help_text=_("Leave empty if the value applies to both sexes."),
    )
    age_min = models.PositiveSmallIntegerField(_("minimum age"))
    age_max = models.PositiveSmallIntegerField(
        _("maximum age"),
        null=True,
        blank=True,
        help_text=_("Inclusive. Leave empty for “and older”."),
    )
    source = models.ForeignKey(
        Source,
        verbose_name=_("source"),
        on_delete=models.PROTECT,
        related_name="%(class)s_rows",
    )

    objects = PopulationQuerySet.as_manager()

    class Meta:
        abstract = True
        constraints = [
            models.CheckConstraint(
                condition=Q(age_max__isnull=True) | Q(age_max__gte=F("age_min")),
                name="%(app_label)s_%(class)s_age_range_valid",
            ),
        ]

    @property
    def age_range(self):
        if self.age_max is None:
            return f"{self.age_min}+"
        return f"{self.age_min}–{self.age_max}"


class NutrientRequirement(PopulationGroup):

    class ValueType(models.TextChoices):
        PRI = "pri", _("Population reference intake")
        AI = "ai", _("Adequate intake")
        SAFE_AND_ADEQUATE = "sai", _("Safe and adequate intake")

    class Basis(models.TextChoices):
        PER_DAY = "per_day", _("Per day")
        PER_MJ = "per_mj", _("Per MJ of energy")

    nutrient = models.ForeignKey(
        Nutrient,
        verbose_name=_("nutrient"),
        on_delete=models.CASCADE,
        related_name="requirements",
    )
    condition = models.ForeignKey(
        "accounts.Condition",
        verbose_name=_("condition"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="nutrient_requirements",
    )
    value_type = models.CharField(_("value type"), max_length=3, choices=ValueType.choices)
    basis = models.CharField(
        _("basis"),
        max_length=10,
        choices=Basis.choices,
        default=Basis.PER_DAY,
    )
    amount = models.DecimalField(_("amount"), max_digits=8, decimal_places=3)

    objects = RequirementQuerySet.as_manager()

    class Meta(PopulationGroup.Meta):
        ordering = ["nutrient", "age_min", "sex"]
        verbose_name = _("nutrient requirement")
        verbose_name_plural = _("nutrient requirements")

    def __str__(self):
        return f"{self.nutrient} {self.sex or '*'} {self.age_range}: {self.amount}"

    def daily_amount(self, user):
        if self.basis == self.Basis.PER_DAY:
            return self.amount
        return self.amount_for_energy(EnergyRequirement.objects.mj_for_user(user))

    def amount_for_energy(self, mj_per_day):
        if self.basis == self.Basis.PER_DAY:
            return self.amount
        if mj_per_day is None:
            return None
        return (self.amount * mj_per_day).quantize(Decimal("0.01"))


class UpperLimit(PopulationGroup):

    class LimitType(models.TextChoices):
        UL = "ul", _("Tolerable upper intake level")
        SAFE = "safe", _("Safe level of intake")
        SAFE_AND_ADEQUATE = "sai", _("Safe and adequate intake")

    class AppliesTo(models.TextChoices):
        ALL = "all", _("All sources")
        ADDED = "added", _("Supplements and fortified foods only")
        FORM = "form", _("One specific form only")

    nutrient = models.ForeignKey(
        Nutrient,
        verbose_name=_("nutrient"),
        on_delete=models.CASCADE,
        related_name="upper_limits",
    )
    condition = models.ForeignKey(
        "accounts.Condition",
        verbose_name=_("condition"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="upper_limits",
    )
    limit_type = models.CharField(
        _("limit type"),
        max_length=4,
        choices=LimitType.choices,
        default=LimitType.UL,
    )
    amount = models.DecimalField(_("amount"), max_digits=8, decimal_places=3)
    applies_to = models.CharField(
        _("applies to"),
        max_length=10,
        choices=AppliesTo.choices,
        default=AppliesTo.ALL,
    )

    form_note = models.CharField(
        _("form"),
        max_length=100,
        blank=True,
        help_text=_("Which form the limit covers, e.g. preformed retinol or folic acid."),
    )

    form = models.ForeignKey(
        NutrientForm,
        verbose_name=_("form"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="upper_limits",
        help_text=_("For a limit on one form: the form it covers (nicotinic acid, nicotinamide)."),
    )

    measured_on = models.ForeignKey(
        Nutrient,
        verbose_name=_("measured on"),
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name="+",
        help_text=_("Compare the limit with this component's intake instead of the nutrient's total."),
    )

    objects = UpperLimitQuerySet.as_manager()

    class Meta(PopulationGroup.Meta):
        ordering = ["nutrient", "age_min", "sex"]
        verbose_name = _("upper limit")
        verbose_name_plural = _("upper limits")
        constraints = [
            *PopulationGroup.Meta.constraints,
            models.CheckConstraint(
                condition=~Q(applies_to="form") | Q(form__isnull=False) | Q(measured_on__isnull=False),
                name="nutrients_upperlimit_form_limit_names_its_form",
            ),
        ]

    def __str__(self):
        return f"UL {self.nutrient} {self.sex or '*'} {self.age_range}: {self.amount}"


class IntakeRange(PopulationGroup):
    nutrient = models.ForeignKey(
        Nutrient,
        verbose_name=_("nutrient"),
        on_delete=models.CASCADE,
        related_name="intake_ranges",
    )
    min_percent = models.PositiveSmallIntegerField(_("minimum (% of energy)"))
    max_percent = models.PositiveSmallIntegerField(_("maximum (% of energy)"))

    class Meta(PopulationGroup.Meta):
        ordering = ["nutrient", "age_min", "sex"]
        verbose_name = _("reference intake range")
        verbose_name_plural = _("reference intake ranges")
        constraints = [
            *PopulationGroup.Meta.constraints,
            models.CheckConstraint(
                condition=Q(min_percent__lt=F("max_percent")),
                name="nutrients_intakerange_min_below_max",
            ),
            models.CheckConstraint(
                condition=Q(max_percent__lte=100),
                name="nutrients_intakerange_max_at_most_100",
            ),
        ]

    def __str__(self):
        return f"{self.nutrient} {self.sex or '*'} {self.age_range}: {self.min_percent}–{self.max_percent}% E"


class EnergyRequirement(PopulationGroup):
    pal = models.DecimalField(_("PAL"), max_digits=2, decimal_places=1)
    mj_per_day = models.DecimalField(_("MJ per day"), max_digits=5, decimal_places=2)

    objects = EnergyQuerySet.as_manager()

    class Meta(PopulationGroup.Meta):
        ordering = ["sex", "age_min", "pal"]
        verbose_name = _("energy requirement")
        verbose_name_plural = _("energy requirements")

    def __str__(self):
        return f"{self.sex or '*'} {self.age_range}, PAL {self.pal}: {self.mj_per_day} MJ"


class EnergyIncrement(models.Model):
    condition = models.OneToOneField(
        "accounts.Condition",
        verbose_name=_("condition"),
        on_delete=models.CASCADE,
        related_name="energy_increment",
    )
    mj_per_day = models.DecimalField(_("extra MJ per day"), max_digits=4, decimal_places=2)
    note = models.CharField(
        _("note"),
        max_length=200,
        blank=True,
        help_text=_("Which situation the value covers, e.g. third trimester."),
    )
    source = models.ForeignKey(
        Source,
        verbose_name=_("source"),
        on_delete=models.PROTECT,
        related_name="energy_increments",
    )

    class Meta:
        verbose_name = _("energy increment")
        verbose_name_plural = _("energy increments")

    def __str__(self):
        return f"{self.condition}: +{self.mj_per_day} MJ"


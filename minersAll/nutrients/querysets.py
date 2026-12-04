from django.db import models
from django.db.models import Q


class PopulationQuerySet(models.QuerySet):
    def for_age_and_sex(self, age, sex):
        if age is None or not sex:
            return self.none()
        return self.filter(
            Q(sex=sex) | Q(sex=""),
            Q(age_max__isnull=True) | Q(age_max__gte=age),
            age_min__lte=age,
        )


class ConditionalQuerySet(PopulationQuerySet):
    def best_match(self, user, prefer):
        rows = self.for_age_and_sex(user.age, user.sex)
        condition_row = (
            rows.filter(condition__in=user.conditions.all())
            .order_by(prefer)
            .first()
        )
        if condition_row:
            return condition_row
        return rows.filter(condition__isnull=True).order_by(prefer).first()


class RequirementQuerySet(ConditionalQuerySet):
    def for_user(self, user, nutrient):
        return self.filter(nutrient=nutrient).best_match(user, prefer="-amount")


class UpperLimitQuerySet(ConditionalQuerySet):
    def for_user(self, user, nutrient):
        return self.filter(nutrient=nutrient).best_match(user, prefer="amount")


class EnergyQuerySet(PopulationQuerySet):
    def mj_for_user(self, user):
        row = (
            self.for_age_and_sex(user.age, user.sex)
            .filter(pal=user.physical_activity_level)
            .first()
        )
        return row.mj_per_day if row else None
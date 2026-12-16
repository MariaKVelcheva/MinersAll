from datetime import date
from decimal import Decimal
from itertools import count

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
from django.test import TestCase

from minersAll.accounts.models import HealthUser
from minersAll.nutrients.models import Nutrient, NutrientForm
from minersAll.supplements.models import Product, ProductIngredient, SupplementLog

_usernames = count(1)


def make_user():
    number = next(_usernames)
    return HealthUser.objects.create_user(
        f"user{number}", f"user{number}@example.com", "Graphite-Chalk-26",
        date_of_birth=date(1990, 1, 1), sex="F", activity_level="moderate",
    )


def imported(external_id="123", source=Product.Source.DSLD):
    return Product.objects.create(
        name="Imported", dose_unit=Product.DoseUnit.TABLET, source=source, external_id=external_id,
    )


class ProductTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_a_user_product_needs_an_owner(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Product.objects.create(name="Magnesium", dose_unit=Product.DoseUnit.TABLET)

    def test_an_imported_product_needs_an_external_id_and_no_owner(self):
        cases = [
            {"external_id": ""},
            {"external_id": "123", "owner": self.user},
        ]
        for extra in cases:
            with self.subTest(**{k: str(v) for k, v in extra.items()}), self.assertRaises(IntegrityError), \
                    transaction.atomic():
                Product.objects.create(
                    name="Imported", dose_unit=Product.DoseUnit.TABLET, source=Product.Source.DSLD, **extra,
                )

    def test_an_import_cannot_be_added_twice(self):
        imported("123")
        with self.assertRaises(IntegrityError), transaction.atomic():
            imported("123")

    def test_the_same_id_can_exist_in_two_databases(self):
        imported("123", source=Product.Source.DSLD)
        imported("123", source=Product.Source.COMPLALIM)
        self.assertEqual(Product.objects.count(), 2)

    def test_users_can_make_many_products_without_an_external_id(self):
        for name in ("Magnesium", "Vitamin D"):
            Product.objects.create(name=name, dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        self.assertEqual(self.user.supplement_products.count(), 2)

    def test_users_see_their_own_and_imported_products_only(self):
        own = Product.objects.create(name="Mine", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        other = Product.objects.create(name="Theirs", dose_unit=Product.DoseUnit.TABLET, owner=make_user())
        database = imported()
        visible = set(Product.objects.visible_to(self.user))
        self.assertEqual(visible, {own, database})
        self.assertNotIn(other, visible)

    def test_name_includes_the_brand(self):
        product = Product(name="Magnesium", brand="Acme", dose_unit=Product.DoseUnit.TABLET)
        self.assertEqual(str(product), "Acme Magnesium")


class ProductIngredientTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.product = Product.objects.create(name="Multi", dose_unit=Product.DoseUnit.TABLET, owner=make_user())
        cls.magnesium = Nutrient.objects.get(code="magnesium")
        cls.folate = Nutrient.objects.get(code="folate")
        cls.folic_acid = NutrientForm.objects.get(code="folic_acid")
        cls.nicotinamide = NutrientForm.objects.get(code="nicotinamide")

    def ingredient(self, nutrient, amount="100", form=None):
        return ProductIngredient(product=self.product, nutrient=nutrient, form=form, amount_per_unit=Decimal(amount))

    def test_amount_must_be_positive(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.ingredient(self.magnesium, amount="0").save()

    def test_a_nutrient_without_forms_appears_once(self):
        self.ingredient(self.magnesium).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.ingredient(self.magnesium, amount="50").save()

    def test_two_forms_of_one_nutrient_can_both_appear(self):
        self.ingredient(self.folate, amount="200", form=self.folic_acid).save()
        methylfolate = NutrientForm.objects.get(code="methylfolate")
        self.ingredient(self.folate, amount="200", form=methylfolate).save()
        self.assertEqual(self.product.ingredients.count(), 2)

    def test_nutrients_with_forms_need_one(self):
        with self.assertRaises(ValidationError):
            self.ingredient(self.folate).full_clean()

    def test_the_form_must_belong_to_the_nutrient(self):
        with self.assertRaises(ValidationError):
            self.ingredient(self.folate, form=self.nicotinamide).full_clean()

    def test_energy_and_hidden_components_cannot_be_ingredients(self):
        for code in ("energy", "retinol"):
            with self.subTest(code=code), self.assertRaises(ValidationError):
                self.ingredient(Nutrient.objects.get(code=code)).full_clean()

    def test_a_plain_nutrient_needs_no_form(self):
        self.ingredient(self.magnesium).full_clean()

    def test_folic_acid_converts_to_dfe(self):
        self.assertEqual(self.ingredient(self.folate, "400", self.folic_acid).amount_in_nutrient_unit, Decimal("680"))

    def test_a_plain_nutrient_keeps_its_label_amount(self):
        self.assertEqual(self.ingredient(self.magnesium, "300").amount_in_nutrient_unit, Decimal("300"))


class SupplementLogTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.product = Product.objects.create(name="Magnesium", dose_unit=Product.DoseUnit.TABLET, owner=self.user)

    def test_units_must_be_positive(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            SupplementLog.objects.create(user=self.user, product=self.product, units=0)

    def test_half_units_are_allowed(self):
        log = SupplementLog(user=self.user, product=self.product, units=Decimal("0.5"))
        log.full_clean()

    def test_users_cannot_log_another_users_product(self):
        log = SupplementLog(user=make_user(), product=self.product, units=1)
        with self.assertRaises(ValidationError):
            log.full_clean()

    def test_users_can_log_imported_products(self):
        SupplementLog(user=self.user, product=imported(), units=1).full_clean()

    def test_a_logged_product_cannot_be_deleted_on_its_own(self):
        SupplementLog.objects.create(user=self.user, product=self.product, units=1)
        with self.assertRaises(RestrictedError):
            self.product.delete()

    def test_deleting_a_user_deletes_their_products_and_logs(self):
        SupplementLog.objects.create(user=self.user, product=self.product, units=1)
        self.user.delete()
        self.assertFalse(Product.objects.filter(pk=self.product.pk).exists())
        self.assertFalse(SupplementLog.objects.exists())


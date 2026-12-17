from datetime import date
from decimal import Decimal
from itertools import count

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import RestrictedError
from django.test import TestCase
from django.urls import reverse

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


class ProductPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()
        cls.magnesium = Nutrient.objects.get(code="magnesium")
        cls.folic_acid = NutrientForm.objects.get(code="folic_acid")

    def setUp(self):
        self.client.force_login(self.user)

    def form_data(self, lines, name="Magnesium plus", **extra):
        """POST data for the product form: details, then one formset row per line."""
        data = {
            "name": name, "brand": "Acme", "dose_unit": Product.DoseUnit.TABLET,
            "ingredients-TOTAL_FORMS": str(len(lines)), "ingredients-INITIAL_FORMS": "0",
            "ingredients-MIN_NUM_FORMS": "1", "ingredients-MAX_NUM_FORMS": "1000",
        }
        for index, (ingredient, amount) in enumerate(lines):
            data[f"ingredients-{index}-ingredient"] = ingredient
            data[f"ingredients-{index}-amount_per_unit"] = amount
        return data | extra

    def test_list_shows_only_the_users_products(self):
        Product.objects.create(name="Mine", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        Product.objects.create(name="Theirs", dose_unit=Product.DoseUnit.TABLET, owner=make_user())
        response = self.client.get(reverse("supplement_products"))
        self.assertContains(response, "Mine")
        self.assertNotContains(response, "Theirs")

    def test_creating_a_product_saves_its_label_lines(self):
        lines = [(f"nutrient-{self.magnesium.pk}", "150"), (f"form-{self.folic_acid.pk}", "400")]
        response = self.client.post(reverse("supplement_product_new"), self.form_data(lines))
        self.assertRedirects(response, reverse("supplement_products"))
        product = Product.objects.get(owner=self.user)
        self.assertEqual(product.source, Product.Source.USER)
        folate = product.ingredients.get(form=self.folic_acid)
        self.assertEqual((folate.nutrient.code, folate.amount_per_unit), ("folate", Decimal("400")))

    def test_empty_extra_lines_are_ignored(self):
        lines = [(f"nutrient-{self.magnesium.pk}", "150"), ("", ""), ("", "")]
        self.client.post(reverse("supplement_product_new"), self.form_data(lines))
        self.assertEqual(ProductIngredient.objects.count(), 1)

    def test_a_product_needs_at_least_one_line(self):
        response = self.client.post(reverse("supplement_product_new"), self.form_data([("", "")]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.exists())

    def test_the_same_ingredient_twice_is_refused(self):
        lines = [(f"nutrient-{self.magnesium.pk}", "150"), (f"nutrient-{self.magnesium.pk}", "50")]
        response = self.client.post(reverse("supplement_product_new"), self.form_data(lines))
        self.assertContains(response, "Each ingredient can appear only once.")
        self.assertFalse(Product.objects.exists())

    def test_ingredient_choices_offer_forms_not_bare_folate(self):
        content = self.client.get(reverse("supplement_product_new")).content.decode()
        self.assertIn("Folate: Folic acid · µg", content)
        folate = Nutrient.objects.get(code="folate")
        self.assertNotIn(f'value="nutrient-{folate.pk}"', content)
        self.assertNotIn("Retinol", content)
        self.assertNotIn("Energy", content)

    def test_another_users_product_cannot_be_edited_or_deleted(self):
        theirs = Product.objects.create(name="Theirs", dose_unit=Product.DoseUnit.TABLET, owner=make_user())
        self.assertEqual(self.client.get(reverse("supplement_product_edit", args=[theirs.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("supplement_product_delete", args=[theirs.pk])).status_code, 404)
        self.assertTrue(Product.objects.filter(pk=theirs.pk).exists())

    def test_a_logged_product_is_not_deleted(self):
        product = Product.objects.create(name="Logged", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        SupplementLog.objects.create(user=self.user, product=product, units=1)
        response = self.client.post(reverse("supplement_product_delete", args=[product.pk]), follow=True)
        self.assertContains(response, "is in your journal, so it can&#x27;t be deleted.")
        self.assertTrue(Product.objects.filter(pk=product.pk).exists())

    def test_an_unlogged_product_is_deleted(self):
        product = Product.objects.create(name="Unused", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        self.client.post(reverse("supplement_product_delete", args=[product.pk]))
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())

    def test_editing_shows_saved_lines_and_can_remove_one(self):
        product = Product.objects.create(name="Duo", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        magnesium = ProductIngredient.objects.create(product=product, nutrient=self.magnesium, amount_per_unit=150)
        folate = ProductIngredient.objects.create(
            product=product, nutrient=self.folic_acid.nutrient, form=self.folic_acid, amount_per_unit=400,
        )
        url = reverse("supplement_product_edit", args=[product.pk])
        content = self.client.get(url).content.decode()
        self.assertIn(f'value="form-{self.folic_acid.pk}" selected', content)

        data = {
            "name": "Duo", "brand": "", "dose_unit": Product.DoseUnit.TABLET,
            "ingredients-TOTAL_FORMS": "2", "ingredients-INITIAL_FORMS": "2",
            "ingredients-MIN_NUM_FORMS": "1", "ingredients-MAX_NUM_FORMS": "1000",
            "ingredients-0-id": magnesium.pk, "ingredients-0-ingredient": f"nutrient-{self.magnesium.pk}",
            "ingredients-0-amount_per_unit": "200",
            "ingredients-1-id": folate.pk, "ingredients-1-ingredient": f"form-{self.folic_acid.pk}",
            "ingredients-1-amount_per_unit": "400", "ingredients-1-DELETE": "on",
        }
        self.assertRedirects(self.client.post(url, data), reverse("supplement_products"))
        self.assertEqual(list(product.ingredients.values_list("amount_per_unit", flat=True)), [Decimal("200")])

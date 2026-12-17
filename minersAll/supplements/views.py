from django.contrib import messages
from django.db import transaction
from django.db.models import RestrictedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views import View
from django.views.generic import ListView

from minersAll.accounts.mixins import ProfileCompleteRequiredMixin
from minersAll.supplements.forms import IngredientFormSet, ProductForm, ingredient_choices
from minersAll.supplements.models import Product

FORM_TEMPLATE = "supplements/product_form.html"


class ProductListView(ProfileCompleteRequiredMixin, ListView):
    template_name = "supplements/product_list.html"
    context_object_name = "products"

    def get_queryset(self):
        return (
            Product.objects.filter(owner=self.request.user)
            .prefetch_related("ingredients__nutrient", "ingredients__form")
        )


class ProductFormView(ProfileCompleteRequiredMixin, View):
    """Product details and its label lines, saved together or not at all."""

    def get_product(self):
        return Product(owner=self.request.user)

    def forms(self, product, data=None):
        form = ProductForm(data, instance=product)
        formset = IngredientFormSet(data, instance=product, form_kwargs={"choices": ingredient_choices()})
        return form, formset

    def render_forms(self, form, formset):
        product = form.instance
        return render(self.request, FORM_TEMPLATE, {"form": form, "formset": formset, "product": product})

    def get(self, request, *args, **kwargs):
        return self.render_forms(*self.forms(self.get_product()))

    def post(self, request, *args, **kwargs):
        form, formset = self.forms(self.get_product(), request.POST)
        if not (form.is_valid() and formset.is_valid()):
            return self.render_forms(form, formset)

        with transaction.atomic():
            product = form.save()
            formset.instance = product
            formset.save()
        messages.success(request, _("Saved %(product)s.") % {"product": product})
        return redirect("supplement_products")


class ProductCreateView(ProductFormView):
    pass


class ProductUpdateView(ProductFormView):

    def get_product(self):
        # Only the owner's products: another user's ID is simply "not found".
        return get_object_or_404(Product, pk=self.kwargs["pk"], owner=self.request.user)


class ProductDeleteView(ProfileCompleteRequiredMixin, View):

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk, owner=request.user)
        name = str(product)
        try:
            product.delete()
        except RestrictedError:
            messages.error(request, _("%(product)s is in your journal, so it can't be deleted.") % {"product": name})
        else:
            messages.success(request, _("Deleted %(product)s.") % {"product": name})
        return redirect("supplement_products")


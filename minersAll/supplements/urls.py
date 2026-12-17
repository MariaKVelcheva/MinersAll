from django.urls import path

from minersAll.supplements import views

urlpatterns = [
    path("", views.ProductListView.as_view(), name="supplement_products"),
    path("new/", views.ProductCreateView.as_view(), name="supplement_product_new"),
    path("<int:pk>/edit/", views.ProductUpdateView.as_view(), name="supplement_product_edit"),
    path("<int:pk>/delete/", views.ProductDeleteView.as_view(), name="supplement_product_delete"),
]


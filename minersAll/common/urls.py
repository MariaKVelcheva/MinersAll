from django.urls import path

from minersAll.common import views

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("about/numbers/", views.AboutNumbersView.as_view(), name="about_numbers"),
    path("privacy/", views.PrivacyView.as_view(), name="privacy"),
]


from django.urls import path

from minersAll.common import views

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
]


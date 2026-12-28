from django.contrib.auth import views as auth_views
from django.urls import path

from . import views


urlpatterns = [
    path("signup/", views.SignUpView.as_view(), name="signup"),
    path("login/", views.LoginUserView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("onboarding/", views.OnboardingView.as_view(), name="onboarding"),
    path("delete/", views.DeleteAccountView.as_view(), name="delete_account"),
]


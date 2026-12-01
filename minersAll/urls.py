from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path("", include("minersAll.common.urls")),
    path("account/", include("minersAll.accounts.urls")),

]

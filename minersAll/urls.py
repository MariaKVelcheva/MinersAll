from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path("", include("minersAll.common.urls")),
    path("account/", include("minersAll.accounts.urls")),
    path("nutrients/", include("minersAll.nutrients.urls")),
    path("foods/", include("minersAll.foods.urls")),
    path("journal/", include("minersAll.journal.urls")),
    path("supplements/", include("minersAll.supplements.urls")),

]

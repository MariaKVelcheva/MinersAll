from django.urls import path, register_converter

from minersAll.journal import views
from minersAll.journal.converters import DateConverter

register_converter(DateConverter, "date")

urlpatterns = [
    path("", views.DayView.as_view(), name="journal"),
    path("<date:day>/", views.DayView.as_view(), name="journal_day"),
    path("<date:day>/add/", views.AddFoodView.as_view(), name="journal_add"),
    path("remove/<int:pk>/", views.RemoveFoodView.as_view(), name="journal_remove"),
]


from django.urls import path, register_converter

from minersAll.journal import views
from minersAll.journal.converters import DateConverter

register_converter(DateConverter, "date")

urlpatterns = [
    path("", views.DayView.as_view(), name="journal"),
    path("demo/", views.StartDemoView.as_view(), name="demo"),
    path("<date:day>/", views.DayView.as_view(), name="journal_day"),
    path("<date:day>/add/", views.AddFoodView.as_view(), name="journal_add"),
    path("remove/<int:pk>/", views.RemoveFoodView.as_view(), name="journal_remove"),
    path("<date:day>/supplements/add/", views.AddSupplementView.as_view(), name="journal_add_supplement"),
    path("<date:day>/supplements/repeat/", views.RepeatSupplementsView.as_view(), name="journal_repeat_supplements"),
    path("supplements/remove/<int:pk>/", views.RemoveSupplementView.as_view(), name="journal_remove_supplement"),
]


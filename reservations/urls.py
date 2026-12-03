from django.urls import path

from reservations.views import reservation_cancel, reservation_create, reservation_list

app_name = "reservations"

urlpatterns = [
    path("", reservation_list, name="list"),
    path("new/", reservation_create, name="create"),
    path("<int:pk>/cancel/", reservation_cancel, name="cancel"),
]

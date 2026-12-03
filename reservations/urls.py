from django.urls import path

from reservations.views import (
    reservation_availability,
    reservation_calendar,
    reservation_cancel,
    reservation_confirmation,
    reservation_create,
    reservation_hold,
    reservation_list,
    reservation_release_hold,
    reservation_update,
)

app_name = "reservations"

urlpatterns = [
    path("", reservation_list, name="list"),
    path("new/", reservation_create, name="create"),
    path("availability/", reservation_availability, name="availability"),
    path("hold/", reservation_hold, name="hold"),
    path("hold/release/", reservation_release_hold, name="release_hold"),
    path("<int:pk>/confirmed/", reservation_confirmation, name="confirmation"),
    path("<int:pk>/calendar.ics", reservation_calendar, name="calendar"),
    path("<int:pk>/edit/", reservation_update, name="update"),
    path("<int:pk>/cancel/", reservation_cancel, name="cancel"),
]

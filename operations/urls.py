from django.urls import path

from operations import views

app_name = "operations"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("reservations/", views.reservation_list, name="reservations"),
    path("reservations/add/", views.reservation_create, name="reservation_create"),
    path("reservations/<int:pk>/edit/", views.reservation_edit, name="reservation_edit"),
    path("reservations/<int:pk>/delete/", views.reservation_delete, name="reservation_delete"),
    path("reservations/availability/", views.staff_reservation_availability, name="reservation_availability"),
    path("reservations/time-slots/", views.staff_reservation_time_slots, name="reservation_time_slots"),
    path("reservations/hold/", views.staff_reservation_hold, name="reservation_hold"),
    path("reservations/hold/release/", views.staff_reservation_release_hold, name="reservation_release_hold"),
    path("reservations/customer-context/", views.booking_customer_context, name="booking_customer_context"),
    path("customers/", views.customers, name="customers"),
    path("customers/<int:pk>/", views.customer_detail, name="customer_detail"),
    path("employees/", views.employees, name="employees"),
    path("profile/", views.staff_profile, name="staff_profile"),
    path("attendance/", views.attendance, name="attendance"),
    path("attendance/action/", views.attendance_action, name="attendance_action"),
    path("inventory/", views.inventory, name="inventory"),
    path("inventory/add/", views.inventory_create, name="inventory_create"),
    path("inventory/<int:pk>/edit/", views.inventory_edit, name="inventory_edit"),
    path("inventory/<int:pk>/delete/", views.inventory_delete, name="inventory_delete"),
    path("inventory/<int:pk>/adjust/", views.inventory_adjust, name="inventory_adjust"),
    path("floor/", views.floor, name="floor"),
    path("floor/snapshot/", views.floor_snapshot, name="floor_snapshot"),
    path("floor/reservations/<int:pk>/assign/", views.assign_seat, name="assign_seat"),
    path("floor/reservations/<int:pk>/check-in/", views.check_in_visit, name="check_in_visit"),
    path("floor/reservations/<int:pk>/no-show/", views.mark_no_show, name="mark_no_show"),
    path("floor/reservations/<int:pk>/complete/", views.complete_visit, name="complete_visit"),
    path("floor/seats/<int:pk>/toggle/", views.toggle_seat, name="toggle_seat"),
    path("reports/", views.reports, name="reports"),
]

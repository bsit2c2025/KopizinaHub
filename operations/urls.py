from django.urls import path

from operations import views

app_name = "operations"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("reservations/", views.reservation_list, name="reservations"),
    path("reservations/add/", views.reservation_create, name="reservation_create"),
    path("reservations/<int:pk>/edit/", views.reservation_edit, name="reservation_edit"),
    path("reservations/<int:pk>/delete/", views.reservation_delete, name="reservation_delete"),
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
    path("floor/reservations/<int:pk>/assign/", views.assign_seat, name="assign_seat"),
    path("floor/seats/<int:pk>/toggle/", views.toggle_seat, name="toggle_seat"),
    path("reports/", views.reports, name="reports"),
]

from django.urls import path

from administration import views

app_name = "administration"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("customers/", views.customer_list, name="customers"),
    path("customers/add/", views.customer_create, name="customer_create"),
    path("customers/<int:pk>/edit/", views.customer_edit, name="customer_edit"),
    path("customers/<int:pk>/deactivate/", views.customer_deactivate, name="customer_deactivate"),
    path("employees/", views.employee_list, name="employees"),
    path("employees/add/", views.employee_create, name="employee_create"),
    path("employees/<int:pk>/edit/", views.employee_edit, name="employee_edit"),
    path("employees/<int:pk>/deactivate/", views.employee_deactivate, name="employee_deactivate"),
    path("seats/", views.seat_list, name="seats"),
    path("seats/add/", views.seat_create, name="seat_create"),
    path("seats/<int:pk>/edit/", views.seat_edit, name="seat_edit"),
    path("seats/<int:pk>/deactivate/", views.seat_deactivate, name="seat_deactivate"),
    path("reports/", views.reports, name="reports"),
    path("transactions/", views.transactions, name="transactions"),
]

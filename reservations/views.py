from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.access import customer_required
from reservations.forms import ReservationForm
from reservations.models import Reservation


@customer_required
def reservation_list(request):
    reservations = request.user.reservations.select_related("seat").order_by("-visit_date", "-created_at")
    return render(request, "reservations/list.html", {"reservations": reservations})


@customer_required
def reservation_create(request):
    form = ReservationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        reservation = form.save(commit=False)
        reservation.customer = request.user
        reservation.amount = reservation.expected_amount
        reservation.save()
        messages.success(request, f"Reservation {reservation.reference} was submitted for staff confirmation.")
        return redirect("reservations:list")
    return render(request, "reservations/form.html", {"form": form, "page_title": "Reserve a desk"})


@customer_required
@require_POST
def reservation_cancel(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, customer=request.user)
    if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}:
        messages.error(request, "This reservation can no longer be cancelled online.")
    else:
        reservation.status = Reservation.Status.CANCELLED
        reservation.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Reservation {reservation.reference} was cancelled.")
    return redirect("reservations:list")

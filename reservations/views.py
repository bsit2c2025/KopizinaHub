import json
import uuid
from datetime import datetime, timedelta, timezone as dt_timezone

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.access import customer_required
from reservations.availability import (
    HOLD_DURATION,
    available_slots_for_date,
    end_time_for_rate,
    is_open_date,
    month_available_days,
    seat_statuses,
    start_times_for_rate,
)
from reservations.forms import FUTURE_RESERVATION_LIMIT, ReservationCancellationForm, ReservationForm
from reservations.models import Reservation, Seat, SeatHold
from reservations.rates import BOOKING_RATES, RATE_BY_CODE


def _add_validation_errors(form, exc):
    for field, errors in exc.error_dict.items():
        for error in errors:
            form.add_error(field if field in form.fields else None, error)


def _parse_slot_data(request):
    visit_date = parse_date(request.GET.get("date", ""))
    start_raw = request.GET.get("start_time", "")
    start_time = None
    if start_raw:
        try:
            start_time = datetime.strptime(start_raw, "%H:%M").time()
        except ValueError:
            return None, None
    return visit_date, start_time


def _booking_context(request, form, page_title, reservation=None, booking_customer=None, staff_mode=False):
    booking_customer = booking_customer or (None if staff_mode else request.user)
    profile = getattr(booking_customer, "profile", None) if booking_customer else None
    literati_active = bool(profile and profile.literati_expires_on and profile.literati_expires_on >= timezone.localdate())
    return {
        "form": form,
        "page_title": page_title,
        "reservation": reservation,
        "booking_customer": booking_customer,
        "booking_customer_name": (
            booking_customer.get_full_name() or booking_customer.email
            if booking_customer else ""
        ),
        "booking_customer_email": booking_customer.email if booking_customer else "",
        "booking_staff_mode": staff_mode,
        "booking_stages": [
            {"label": "Customer", "name": "customer"},
            {"label": "Rate", "name": "rate"},
            {"label": "Date & time", "name": "visit"},
            {"label": "Seat", "name": "seat"},
            {"label": "Review", "name": "review"},
        ] if staff_mode else [
            {"label": "Rate", "name": "rate"},
            {"label": "Date & time", "name": "visit"},
            {"label": "Seat", "name": "seat"},
            {"label": "Review", "name": "review"},
        ],
        "booking_rates": BOOKING_RATES,
        "seat_groups": [
            {"code": "window", "label": "Window booths", "note": "Natural light · Maharlika Highway view", "seats": Seat.objects.filter(zone=Seat.Zone.WINDOW, is_active=True).order_by("code")},
            {"code": "focus", "label": "Solo focus cubicles", "note": "Privacy dividers · task lamps", "seats": Seat.objects.filter(zone=Seat.Zone.FOCUS, is_active=True).order_by("code")},
            {"code": "group", "label": "Collaborative group tables", "note": "Central lounge", "seats": Seat.objects.filter(zone=Seat.Zone.GROUP, is_active=True).order_by("code")},
        ],
        "availability_url": reverse("operations:reservation_availability") if staff_mode else reverse("reservations:availability"),
        "hold_url": reverse("operations:reservation_hold") if staff_mode else reverse("reservations:hold"),
        "release_hold_url": reverse("operations:reservation_release_hold") if staff_mode else reverse("reservations:release_hold"),
        "customer_context_url": reverse("operations:booking_customer_context") if staff_mode else "",
        "exclude_reservation_id": reservation.pk if reservation else "",
        "literati_active": literati_active,
        "booking_cancel_url": reverse("operations:reservations") if staff_mode else reverse("reservations:list"),
    }


@customer_required
def reservation_list(request):
    reservations = request.user.reservations.select_related("seat").order_by("-visit_date", "-created_at")
    return render(request, "reservations/list.html", {"reservations": reservations, "today": timezone.localdate()})


@customer_required
def reservation_create(request):
    initial = {}
    if request.method != "POST":
        if request.GET.get("rate") in RATE_BY_CODE:
            initial["pass_type"] = request.GET["rate"]
        if parse_date(request.GET.get("date", "")):
            initial["visit_date"] = parse_date(request.GET["date"])
    form = ReservationForm(request.POST or None, customer=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            request.user.__class__.objects.select_for_update().get(pk=request.user.pk)
            active_count = request.user.reservations.filter(
                visit_date__gte=timezone.localdate(),
                status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
            ).count()
            if active_count >= FUTURE_RESERVATION_LIMIT:
                form.add_error(
                    "visit_date",
                    "You already have four future reservations. Cancel or complete one before booking another.",
                )
            hold = None
            if not form.errors and form.cleaned_data.get("seat"):
                hold = SeatHold.objects.select_for_update().filter(
                    customer=request.user,
                    token=form.cleaned_data.get("hold_token"),
                    expires_at__gt=timezone.now(),
                ).first()
                if not hold or hold.seat_id != form.cleaned_data["seat"].pk:
                    form.add_error("seat", "Your seat hold expired. Select the seat again to continue.")
                else:
                    Seat.objects.select_for_update().get(pk=hold.seat_id)
            if not form.errors:
                reservation = form.save(commit=False)
                reservation.customer = request.user
                reservation.status = Reservation.Status.PENDING
                reservation.assigned_by = None
                try:
                    reservation.full_clean()
                    with transaction.atomic():
                        reservation.save()
                except ValidationError as exc:
                    _add_validation_errors(form, exc)
                except IntegrityError:
                    form.add_error("seat", "That seat is already reserved during that time.")
                else:
                    if hold:
                        hold.delete()
        if not form.errors:
            messages.success(request, f"Reservation {reservation.reference} is waiting for staff confirmation.")
            return redirect("reservations:confirmation", pk=reservation.pk)
    return render(request, "reservations/form.html", _booking_context(request, form, "Reserve your coworking desk"))


@customer_required
def reservation_update(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, customer=request.user)
    if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED} or reservation.visit_date < timezone.localdate():
        messages.error(request, "This reservation can no longer be changed online.")
        return redirect("reservations:list")
    form = ReservationForm(request.POST or None, instance=reservation, customer=request.user)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            request.user.__class__.objects.select_for_update().get(pk=request.user.pk)
            active_count = request.user.reservations.filter(
                visit_date__gte=timezone.localdate(),
                status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
            ).exclude(pk=reservation.pk).count()
            if active_count >= FUTURE_RESERVATION_LIMIT:
                form.add_error(
                    "visit_date",
                    "You already have four future reservations. Cancel or complete one before booking another.",
                )
            hold = None
            seat = form.cleaned_data.get("seat")
            seat_unchanged = bool(
                seat
                and reservation.seat_id == seat.pk
                and reservation.visit_date == form.cleaned_data.get("visit_date")
                and reservation.start_time == form.cleaned_data.get("start_time")
                and reservation.end_time == form.cleaned_data.get("end_time")
                and reservation.pass_type == form.cleaned_data.get("pass_type")
                and reservation.party_size == form.cleaned_data.get("party_size")
            )
            if seat and not seat_unchanged:
                hold = SeatHold.objects.select_for_update().filter(
                    customer=request.user,
                    token=form.cleaned_data.get("hold_token"),
                    expires_at__gt=timezone.now(),
                ).first()
                if not hold or hold.seat_id != seat.pk:
                    form.add_error("seat", "Your seat hold expired. Select the seat again to continue.")
                else:
                    Seat.objects.select_for_update().get(pk=hold.seat_id)
            elif seat:
                Seat.objects.select_for_update().get(pk=seat.pk)
            if not form.errors:
                reservation = form.save(commit=False)
                reservation.status = Reservation.Status.PENDING
                reservation.assigned_by = None
                try:
                    reservation.full_clean()
                    with transaction.atomic():
                        reservation.save()
                except ValidationError as exc:
                    _add_validation_errors(form, exc)
                except IntegrityError:
                    form.add_error("seat", "That seat is already reserved during that time.")
                else:
                    if hold:
                        hold.delete()
        if not form.errors:
            messages.success(request, f"Reservation {reservation.reference} was updated and returned to staff review.")
            return redirect("reservations:confirmation", pk=reservation.pk)
    return render(request, "reservations/form.html", _booking_context(request, form, f"Modify {reservation.reference}", reservation))


@customer_required
def reservation_confirmation(request, pk):
    reservation = get_object_or_404(Reservation.objects.select_related("seat", "customer"), pk=pk, customer=request.user)
    quote = {
        "subtotal": reservation.amount + reservation.discount_amount,
        "discount": reservation.discount_amount,
        "total": reservation.amount,
    }
    return render(request, "reservations/confirmation.html", {"reservation": reservation, "quote": quote})


@customer_required
@require_GET
def reservation_availability(request):
    return reservation_availability_for_customer(request, request.user)


def reservation_availability_for_customer(request, customer):
    pass_type = request.GET.get("pass_type", "")
    rate = RATE_BY_CODE.get(pass_type)
    if not rate or not rate.get("reservable"):
        return JsonResponse({"error": "Choose a single-visit rate."}, status=400)
    try:
        party_size = int(request.GET.get("party_size", "1"))
    except ValueError:
        return JsonResponse({"error": "Choose a valid guest count."}, status=400)
    if not 1 <= party_size <= 5:
        return JsonResponse({"error": "Guest count must be between one and five."}, status=400)
    exclude_id = request.GET.get("exclude_reservation_id")
    if exclude_id:
        if not exclude_id.isdecimal() or not customer.reservations.filter(pk=int(exclude_id)).exists():
            return JsonResponse({"error": "Invalid reservation."}, status=400)
    month_raw = request.GET.get("month", "")
    if month_raw:
        try:
            year, month = map(int, month_raw.split("-", 1))
            days = month_available_days(
                pass_type, year, month, party_size, customer,
                exclude_reservation_id=exclude_id,
                hold_owner=request.user,
            )
        except (ValueError, OverflowError):
            return JsonResponse({"error": "Choose a valid calendar month."}, status=400)
        return JsonResponse({"available_dates": days})

    visit_date, start_time = _parse_slot_data(request)
    if not visit_date:
        return JsonResponse({"error": "Choose a valid visit date."}, status=400)
    if not is_open_date(visit_date):
        return JsonResponse({"error": "Kopizina is closed on Sundays."}, status=400)
    if not start_time:
        slots = available_slots_for_date(
            pass_type, visit_date, party_size, customer, exclude_reservation_id=exclude_id,
            hold_owner=request.user,
        )
        return JsonResponse({"slots": [
            {"start": slot["start"].strftime("%H:%M"), "end": slot["end"].strftime("%H:%M"), "available_count": slot["available_count"]}
            for slot in slots
        ]})
    if start_time not in start_times_for_rate(pass_type, visit_date):
        return JsonResponse({"error": "That start time is not available for this rate."}, status=400)
    states = seat_statuses(
        pass_type, visit_date, start_time, party_size, customer,
        exclude_reservation_id=exclude_id,
        hold_owner=request.user,
    )
    return JsonResponse({
        "end_time": end_time_for_rate(pass_type, start_time).strftime("%H:%M"),
        "seats": [{
            "id": row["seat"].pk,
            "code": row["seat"].code,
            "zone": row["seat"].zone,
            "zone_label": row["seat"].get_zone_display(),
            "capacity": row["seat"].capacity,
            "state": row["state"],
        } for row in states],
    })


@customer_required
@require_POST
def reservation_hold(request):
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Choose a valid date, time, and seat."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Choose a valid date, time, and seat."}, status=400)
    return create_seat_hold(request.user, payload)


def create_seat_hold(customer, payload, hold_owner=None):
    hold_owner = hold_owner or customer
    try:
        pass_type = payload.get("pass_type", "")
        visit_date = parse_date(payload.get("date", ""))
        start_time = datetime.strptime(payload.get("start_time", ""), "%H:%M").time()
        seat_id = int(payload.get("seat_id"))
        party_size = int(payload.get("party_size", 1))
        exclude_id = payload.get("exclude_reservation_id")
        seat = Seat.objects.get(pk=seat_id)
    except (AttributeError, TypeError, ValueError, Seat.DoesNotExist):
        return JsonResponse({"error": "Choose a valid date, time, and seat."}, status=400)

    if not isinstance(pass_type, str):
        return JsonResponse({"error": "Choose a valid rate."}, status=400)
    rate = RATE_BY_CODE.get(pass_type)
    if not rate or not rate.get("reservable") or not visit_date or not is_open_date(visit_date):
        return JsonResponse({"error": "That rate or date cannot be booked."}, status=400)
    if not 1 <= party_size <= 5 or start_time not in start_times_for_rate(pass_type, visit_date):
        return JsonResponse({"error": "That time or guest count is not available for this rate."}, status=400)
    if exclude_id and (
        not str(exclude_id).isdecimal()
        or not customer.reservations.filter(pk=int(exclude_id)).exists()
    ):
        return JsonResponse({"error": "Invalid reservation."}, status=400)

    exclude_reservation = None
    if exclude_id:
        exclude_reservation = customer.reservations.filter(pk=int(exclude_id)).first()
    with transaction.atomic():
        customer = customer.__class__.objects.select_for_update().get(pk=customer.pk)
        active_count = customer.reservations.filter(
            visit_date__gte=timezone.localdate(),
            status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
        ).exclude(pk=exclude_reservation.pk if exclude_reservation else None).count()
        if active_count >= FUTURE_RESERVATION_LIMIT:
            return JsonResponse({
                "error": "You already have four future reservations. Cancel or complete one before booking another."
            }, status=409)
        Seat.objects.select_for_update().get(pk=seat.pk)
        statuses = seat_statuses(
            pass_type, visit_date, start_time, party_size, customer,
            exclude_reservation_id=exclude_id,
            hold_owner=hold_owner,
        )
        state = next((row["state"] for row in statuses if row["seat"].pk == seat.pk), "unavailable")
        if state not in {"open", "yours"}:
            return JsonResponse({"error": "That seat was just taken. Please choose another open seat."}, status=409)
        end_time = end_time_for_rate(pass_type, start_time)
        hold, _ = SeatHold.objects.update_or_create(
            customer=customer, held_by=hold_owner,
            defaults={
                "seat": seat,
                "visit_date": visit_date,
                "start_time": start_time,
                "end_time": end_time,
                "pass_type": pass_type,
                "party_size": party_size,
                "token": uuid.uuid4(),
                "expires_at": timezone.now() + HOLD_DURATION,
            },
        )
    return JsonResponse({
        "token": str(hold.token),
        "expires_at": hold.expires_at.isoformat(),
        "seconds_remaining": int(HOLD_DURATION.total_seconds()),
        "seat": seat.code,
    })


@customer_required
@require_POST
def reservation_release_hold(request):
    SeatHold.objects.filter(customer=request.user, held_by=request.user).delete()
    return JsonResponse({"released": True})


@customer_required
@require_GET
def reservation_calendar(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, customer=request.user)
    start = datetime.combine(reservation.visit_date, reservation.start_time or datetime.min.time())
    end = datetime.combine(reservation.visit_date, reservation.end_time or datetime.max.time())
    start_utc = timezone.make_aware(start).astimezone(dt_timezone.utc)
    end_utc = timezone.make_aware(end).astimezone(dt_timezone.utc)
    title = f"Kopizina reservation {reservation.reference}"
    location = "3rd Floor Leonida Building, Maharlika Highway, Lucena City"
    description = f"{reservation.get_pass_type_display()} · {reservation.get_status_display()}"
    escape = lambda value: value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    content = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Kopizina//Reservation//EN", "BEGIN:VEVENT",
        f"UID:{reservation.reference}@kopizina.local",
        f"DTSTAMP:{timezone.now().astimezone(dt_timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART:{start_utc:%Y%m%dT%H%M%SZ}", f"DTEND:{end_utc:%Y%m%dT%H%M%SZ}",
        f"SUMMARY:{escape(title)}", f"LOCATION:{escape(location)}", f"DESCRIPTION:{escape(description)}",
        "END:VEVENT", "END:VCALENDAR", "",
    ])
    response = HttpResponse(content, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{reservation.reference}.ics"'
    return response


@customer_required
@require_http_methods(["GET", "POST"])
def reservation_cancel(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, customer=request.user)
    if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED} or reservation.visit_date < timezone.localdate():
        messages.error(request, "This reservation can no longer be cancelled online.")
        return redirect("reservations:list")

    form = ReservationCancellationForm(
        request.POST if request.method == "POST" else None,
        instance=reservation,
    )
    if request.method == "POST" and form.is_valid():
        reservation.cancellation_reason = form.cleaned_data["cancellation_reason"]
        reservation.status = Reservation.Status.CANCELLED
        reservation.save(update_fields=["cancellation_reason", "status", "updated_at"])
        SeatHold.objects.filter(customer=request.user, held_by=request.user).delete()
        messages.success(request, f"Reservation {reservation.reference} was cancelled.")
        return redirect("reservations:list")
    return render(request, "reservations/cancel.html", {"reservation": reservation, "form": form})

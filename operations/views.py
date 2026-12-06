import json
from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_POST

from accounts.access import floor_manager_required, staff_required
from accounts.models import Profile, User
from operations.forms import BalanceChangeForm, InventoryAdjustmentForm, InventoryItemForm, StaffSelfProfileForm
from operations.models import AttendanceRecord, InventoryItem, InventoryMovement, StaffProfile
from reservations.forms import FUTURE_RESERVATION_LIMIT, SeatAssignmentForm, StaffBookingForm, StaffReservationForm
from reservations.models import LoyaltyAccount, PassTransaction, Reservation, Seat, SeatHold
from reservations.services import record_loyalty_change, record_pass_change
from reservations.views import (
    _add_validation_errors,
    _booking_context,
    create_seat_hold,
    reservation_availability_for_customer,
)

NO_SHOW_GRACE = timedelta(minutes=15)


def _staff_user_queryset():
    return User.objects.filter(role__in=[User.Role.STAFF, User.Role.FLOOR_MANAGER], is_active=True)


@staff_required
def staff_profile(request):
    profile, _ = StaffProfile.objects.get_or_create(user=request.user)
    form = StaffSelfProfileForm(request.POST or None, user=request.user, profile=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your staff profile was updated.")
        return redirect("operations:staff_profile")
    return render(request, "operations/staff_profile.html", {"form": form, "profile": profile})


@staff_required
def dashboard(request):
    today = timezone.localdate()
    active_statuses = [Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN]
    today_reservations = Reservation.objects.filter(visit_date=today).exclude(status=Reservation.Status.CANCELLED)
    paid_today = today_reservations.filter(payment_status=Reservation.PaymentStatus.PAID).aggregate(total=Sum("amount"))["total"]
    context = {
        "today": today,
        "customer_count": User.objects.filter(role=User.Role.CUSTOMER, is_active=True).count(),
        "active_reservation_count": Reservation.objects.filter(visit_date__gte=today, status__in=active_statuses).count(),
        "today_sales": paid_today or Decimal("0.00"),
        "low_stock_count": InventoryItem.objects.filter(is_active=True, quantity__lte=F("reorder_level")).count(),
        "staff_count": _staff_user_queryset().count(),
        "today_reservations": today_reservations.select_related("customer", "seat").order_by("created_at")[:8],
        "today_attendance": AttendanceRecord.objects.filter(work_date=today).select_related("staff_member"),
    }
    return render(request, "operations/dashboard.html", context)


@staff_required
def reservation_list(request):
    queryset = Reservation.objects.select_related("customer", "seat").order_by("-visit_date", "-created_at")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    visit_date = request.GET.get("date", "")
    if query:
        queryset = queryset.filter(
            Q(reference__icontains=query)
            | Q(customer__email__icontains=query)
            | Q(customer__first_name__icontains=query)
            | Q(customer__last_name__icontains=query)
            | Q(seat__code__icontains=query)
        )
    if status in Reservation.Status.values:
        queryset = queryset.filter(status=status)
    if visit_date and parse_date(visit_date):
        queryset = queryset.filter(visit_date=parse_date(visit_date))
    return render(request, "operations/reservations.html", {"reservations": queryset, "q": query, "status": status, "date_filter": visit_date})


@staff_required
def reservation_create(request):
    if request.user.is_superuser or request.user.is_floor_manager:
        customer_id = request.POST.get("customer") if request.method == "POST" else request.GET.get("customer")
        customer = User.objects.filter(
            pk=customer_id, role=User.Role.CUSTOMER, is_active=True
        ).first() if customer_id else None
        form = StaffBookingForm(request.POST or None, customer=customer, hold_owner=request.user)
        if request.method == "POST" and form.is_valid():
            return _save_staff_booking(request, form)
        return render(
            request,
            "reservations/form.html",
            _booking_context(request, form, "Add reservation", booking_customer=customer, staff_mode=True),
        )

    form = StaffReservationForm(
        request.POST or None,
        allow_seat=request.user.is_floor_manager or request.user.is_superuser,
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            customer = form.cleaned_data["customer"]
            customer.__class__.objects.select_for_update().get(pk=customer.pk)
            active_count = customer.reservations.filter(
                visit_date__gte=timezone.localdate(),
                status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
            ).count()
            if active_count >= FUTURE_RESERVATION_LIMIT:
                form.add_error(
                    "visit_date",
                    "You already have four future reservations. Cancel or complete one before booking another.",
                )
            else:
                reservation = form.save(commit=False)
                if reservation.seat:
                    Seat.objects.select_for_update().get(pk=reservation.seat_id)
                    reservation.assigned_by = request.user
                try:
                    with transaction.atomic():
                        reservation.save()
                except IntegrityError:
                    form.add_error("seat", "This seat is already reserved during that time.")
                else:
                    messages.success(request, f"Reservation {reservation.reference} was created.")
                    return redirect("operations:reservations")
    return render(request, "operations/reservation_form.html", {
        "form": form,
        "page_title": "Add reservation",
        "availability_url": reverse("operations:reservation_time_slots"),
    })


@staff_required
def reservation_edit(request, pk):
    reservation = get_object_or_404(Reservation.objects.select_related("customer", "seat"), pk=pk)
    if (
        (request.user.is_superuser or request.user.is_floor_manager)
        and reservation.pass_type != Reservation.PassType.HALF_DAY
    ):
        customer_id = request.POST.get("customer") if request.method == "POST" else request.GET.get("customer")
        customer = User.objects.filter(
            pk=customer_id, role=User.Role.CUSTOMER, is_active=True
        ).first() if customer_id else reservation.customer
        form = StaffBookingForm(request.POST or None, instance=reservation, customer=customer, hold_owner=request.user)
        if request.method == "POST" and form.is_valid():
            return _save_staff_booking(request, form, reservation)
        return render(
            request,
            "reservations/form.html",
            _booking_context(
                request, form, f"Edit {reservation.reference}",
                reservation, booking_customer=customer, staff_mode=True,
            ),
        )

    old_date, old_seat = reservation.visit_date, reservation.seat
    can_assign_seats = request.user.is_floor_manager or request.user.is_superuser
    form = StaffReservationForm(request.POST or None, instance=reservation, allow_seat=can_assign_seats)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            customer = form.cleaned_data["customer"]
            customer.__class__.objects.select_for_update().get(pk=customer.pk)
            active_count = customer.reservations.filter(
                visit_date__gte=timezone.localdate(),
                status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
            ).exclude(pk=reservation.pk).count()
            if active_count >= FUTURE_RESERVATION_LIMIT:
                form.add_error(
                    "visit_date",
                    "You already have four future reservations. Cancel or complete one before booking another.",
                )
            else:
                reservation = form.save(commit=False)
                if not can_assign_seats:
                    if reservation.visit_date != old_date:
                        reservation.seat = None
                        reservation.assigned_by = None
                    else:
                        reservation.seat = old_seat
                elif reservation.seat_id != (old_seat.pk if old_seat else None):
                    reservation.assigned_by = request.user
                if reservation.seat_id:
                    Seat.objects.select_for_update().get(pk=reservation.seat_id)
                try:
                    with transaction.atomic():
                        reservation.save()
                except IntegrityError:
                    form.add_error("seat", "This seat is already reserved during that time.")
                else:
                    messages.success(request, f"Reservation {reservation.reference} was updated.")
                    return redirect("operations:reservations")
    return render(request, "operations/reservation_form.html", {
        "form": form,
        "page_title": f"Edit {reservation.reference}",
        "reservation": reservation,
        "availability_url": reverse("operations:reservation_time_slots"),
    })


def _save_staff_booking(request, form, existing=None):
    customer = form.cleaned_data["customer"]
    seat = form.cleaned_data.get("seat")
    original = form.original_booking
    unchanged = bool(
        original
        and original["customer_id"] == customer.pk
        and original["seat_id"] == (seat.pk if seat else None)
        and original["visit_date"] == form.cleaned_data["visit_date"]
        and original["start_time"] == form.cleaned_data["start_time"]
        and original["end_time"] == form.cleaned_data["end_time"]
        and original["pass_type"] == form.cleaned_data["pass_type"]
        and original["party_size"] == form.cleaned_data["party_size"]
    )
    with transaction.atomic():
        customer.__class__.objects.select_for_update().get(pk=customer.pk)
        active_count = customer.reservations.filter(
            visit_date__gte=timezone.localdate(),
            status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
        ).exclude(pk=existing.pk if existing else None).count()
        if active_count >= FUTURE_RESERVATION_LIMIT:
            form.add_error(
                "visit_date",
                "You already have four future reservations. Cancel or complete one before booking another.",
            )
        hold = None
        if seat:
            Seat.objects.select_for_update().get(pk=seat.pk)
        if seat and not unchanged:
            hold = SeatHold.objects.select_for_update().filter(
                customer=customer,
                held_by=request.user,
                token=form.cleaned_data.get("hold_token"),
                expires_at__gt=timezone.now(),
            ).first()
            if not hold or hold.seat_id != seat.pk:
                form.add_error("seat", "Your seat hold expired. Select the seat again to continue.")
            else:
                Seat.objects.select_for_update().get(pk=hold.seat_id)
        if form.errors:
            return render(
                request,
                "reservations/form.html",
                _booking_context(
                    request, form,
                    f"Edit {existing.reference}" if existing else "Add reservation",
                    existing, booking_customer=customer, staff_mode=True,
                ),
            )
        reservation = form.save(commit=False)
        reservation.assigned_by = request.user if seat and (
            not existing or existing.seat_id != seat.pk or existing.customer_id != customer.pk
        ) else (
            existing.assigned_by if existing and seat else None
        )
        try:
            with transaction.atomic():
                reservation.full_clean()
                reservation.save()
                form.save_m2m()
        except ValidationError as exc:
            _add_validation_errors(form, exc)
            return render(
                request,
                "reservations/form.html",
                _booking_context(
                    request, form,
                    f"Edit {existing.reference}" if existing else "Add reservation",
                    existing, booking_customer=customer, staff_mode=True,
                ),
            )
        except IntegrityError:
            form.add_error("seat", "This seat is already reserved during that time.")
            return render(
                request,
                "reservations/form.html",
                _booking_context(
                    request, form,
                    f"Edit {existing.reference}" if existing else "Add reservation",
                    existing, booking_customer=customer, staff_mode=True,
                ),
            )
        if hold:
            hold.delete()
    messages.success(request, f"Reservation {reservation.reference} was saved.")
    return redirect("operations:reservations")


def _active_booking_customer(customer_id):
    if not str(customer_id or "").isdecimal():
        return None
    return User.objects.filter(
        pk=int(customer_id), role=User.Role.CUSTOMER, is_active=True
    ).first()


@floor_manager_required
@require_GET
def staff_reservation_availability(request):
    customer = _active_booking_customer(request.GET.get("customer_id"))
    if not customer:
        return JsonResponse({"error": "Choose an active customer."}, status=400)
    return reservation_availability_for_customer(request, customer)


@staff_required
@require_GET
def staff_reservation_time_slots(request):
    customer = _active_booking_customer(request.GET.get("customer_id"))
    if not customer:
        return JsonResponse({"error": "Choose an active customer."}, status=400)
    if request.GET.get("start_time"):
        return JsonResponse({"error": "This endpoint only returns available start times."}, status=400)
    return reservation_availability_for_customer(request, customer)


@floor_manager_required
@require_GET
def booking_customer_context(request):
    customer = _active_booking_customer(request.GET.get("customer_id"))
    if not customer:
        return JsonResponse({"error": "Choose an active customer."}, status=400)
    profile = getattr(customer, "profile", None)
    literati_active = bool(
        profile and profile.literati_expires_on
        and profile.literati_expires_on >= timezone.localdate()
    )
    return JsonResponse({
        "name": customer.get_full_name() or customer.email,
        "email": customer.email,
        "literati_active": literati_active,
    })


@floor_manager_required
@require_POST
def staff_reservation_hold(request):
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Choose a valid customer, date, time, and seat."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Choose a valid customer, date, time, and seat."}, status=400)
    customer = _active_booking_customer(payload.get("customer_id"))
    if not customer:
        return JsonResponse({"error": "Choose an active customer."}, status=400)
    return create_seat_hold(customer, payload, hold_owner=request.user)


@floor_manager_required
@require_POST
def staff_reservation_release_hold(request):
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Choose a valid customer."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Choose a valid customer."}, status=400)
    customer = _active_booking_customer(payload.get("customer_id"))
    if not customer:
        return JsonResponse({"error": "Choose an active customer."}, status=400)
    SeatHold.objects.filter(customer=customer, held_by=request.user).delete()
    return JsonResponse({"released": True})


@staff_required
@require_POST
def reservation_delete(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk)
    if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}:
        messages.error(request, "Only pending or confirmed reservations can be cancelled here.")
        return redirect("operations:reservations")
    reservation.status = Reservation.Status.CANCELLED
    reservation.save(update_fields=["status", "updated_at"])
    SeatHold.objects.filter(customer=reservation.customer).delete()
    messages.success(request, f"Reservation {reservation.reference} was cancelled and retained in the record history.")
    return redirect("operations:reservations")


@staff_required
def customers(request):
    query = request.GET.get("q", "").strip()
    queryset = User.objects.filter(role=User.Role.CUSTOMER, is_active=True).annotate(
        reservation_count=Count("reservations", distinct=True)
    ).order_by("last_name", "first_name", "email")
    if query:
        queryset = queryset.filter(
            Q(email__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(profile__phone__icontains=query)
        )
    return render(request, "operations/customers.html", {"customers": queryset, "q": query})


@staff_required
def customer_detail(request, pk):
    customer = get_object_or_404(User, pk=pk, role=User.Role.CUSTOMER)
    profile, _ = Profile.objects.get_or_create(user=customer)
    pass_wallet = customer.pass_wallet
    loyalty_account = customer.loyalty_account
    pass_form = BalanceChangeForm(prefix="pass")
    loyalty_form = BalanceChangeForm(prefix="loyalty")

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "pass":
            pass_form = BalanceChangeForm(request.POST, prefix="pass")
            if pass_form.is_valid():
                delta = pass_form.cleaned_data["delta"]
                try:
                    record_pass_change(
                        customer,
                        delta,
                        PassTransaction.Kind.ISSUE if delta > 0 else PassTransaction.Kind.REDEEM,
                        pass_form.cleaned_data["reason"],
                        request.user,
                    )
                except ValidationError as exc:
                    pass_form.add_error("delta", exc.messages)
                else:
                    messages.success(request, "Flexible-pass balance was updated.")
                    return redirect("operations:customer_detail", pk=customer.pk)
        elif action == "loyalty":
            loyalty_form = BalanceChangeForm(request.POST, prefix="loyalty")
            if loyalty_form.is_valid():
                try:
                    record_loyalty_change(customer, loyalty_form.cleaned_data["delta"], loyalty_form.cleaned_data["reason"], request.user)
                except ValidationError as exc:
                    loyalty_form.add_error("delta", exc.messages)
                else:
                    messages.success(request, "Loyalty balance was updated.")
                    return redirect("operations:customer_detail", pk=customer.pk)

    context = {
        "customer": customer,
        "profile": profile,
        "pass_wallet": pass_wallet,
        "loyalty_account": loyalty_account,
        "pass_transactions": pass_wallet.transactions.select_related("recorded_by", "reservation")[:20],
        "loyalty_transactions": loyalty_account.transactions.select_related("recorded_by", "reservation")[:20],
        "reservations": customer.reservations.select_related("seat").order_by("-created_at")[:10],
        "pass_form": pass_form,
        "loyalty_form": loyalty_form,
    }
    return render(request, "operations/customer_detail.html", context)


@staff_required
def employees(request):
    query = request.GET.get("q", "").strip()
    queryset = _staff_user_queryset().select_related("staff_profile").order_by("last_name", "first_name", "email")
    if query:
        queryset = queryset.filter(
            Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(staff_profile__employee_code__icontains=query)
            | Q(staff_profile__job_title__icontains=query)
        )
    return render(request, "operations/employees.html", {"employees": queryset, "q": query})


@staff_required
def attendance(request):
    today = timezone.localdate()
    current = AttendanceRecord.objects.filter(staff_member=request.user, work_date=today).first()
    records = AttendanceRecord.objects.filter(staff_member=request.user).order_by("-work_date")[:30]
    return render(request, "operations/attendance.html", {"current": current, "records": records, "today": today})


@staff_required
@require_POST
def attendance_action(request):
    today = timezone.localdate()
    now = timezone.now()
    action = request.POST.get("action")
    record = AttendanceRecord.objects.filter(staff_member=request.user, work_date=today).first()
    if action == "clock_in":
        if record:
            messages.error(request, "An attendance record already exists for today.")
        else:
            AttendanceRecord.objects.create(staff_member=request.user, work_date=today, clock_in=now)
            messages.success(request, "You are clocked in.")
    elif action == "clock_out":
        if not record or record.clock_out:
            messages.error(request, "You need an active clock-in before you can clock out.")
        else:
            record.clock_out = now
            record.save(update_fields=["clock_out"])
            messages.success(request, "You are clocked out.")
    else:
        messages.error(request, "Unknown attendance action.")
    return redirect("operations:attendance")


@staff_required
def inventory(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    queryset = InventoryItem.objects.filter(is_active=True)
    if query:
        queryset = queryset.filter(Q(name__icontains=query) | Q(sku__icontains=query))
    if category in InventoryItem.Category.values:
        queryset = queryset.filter(category=category)
    return render(
        request,
        "operations/inventory.html",
        {"items": queryset, "q": query, "category": category, "category_choices": InventoryItem.Category.choices},
    )


@staff_required
def inventory_create(request):
    form = InventoryItemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = form.save()
            if item.quantity:
                InventoryMovement.objects.create(
                    item=item,
                    quantity_delta=item.quantity,
                    reason=form.cleaned_data.get("stock_reason") or "Opening stock",
                    recorded_by=request.user,
                )
        messages.success(request, f"{item.name} was added to inventory.")
        return redirect("operations:inventory")
    return render(request, "operations/inventory_form.html", {"form": form, "page_title": "Add inventory item"})


@staff_required
def inventory_edit(request, pk):
    item = get_object_or_404(InventoryItem, pk=pk)
    form = InventoryItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = InventoryItem.objects.select_for_update().get(pk=pk)
            old_quantity = item.quantity
            for field_name in InventoryItemForm.Meta.fields:
                setattr(item, field_name, form.cleaned_data[field_name])
            item.save()
            change = item.quantity - old_quantity
            if change:
                InventoryMovement.objects.create(
                    item=item,
                    quantity_delta=change,
                    reason=form.cleaned_data["stock_reason"],
                    recorded_by=request.user,
                )
        messages.success(request, f"{item.name} was updated.")
        return redirect("operations:inventory")
    return render(request, "operations/inventory_form.html", {"form": form, "item": item, "page_title": f"Edit {item.name}"})


@staff_required
@require_POST
def inventory_delete(request, pk):
    item = get_object_or_404(InventoryItem, pk=pk)
    item.is_active = False
    item.save(update_fields=["is_active", "updated_at"])
    messages.success(request, f"{item.name} was archived; its stock history is retained.")
    return redirect("operations:inventory")


@staff_required
def inventory_adjust(request, pk):
    item = get_object_or_404(InventoryItem, pk=pk, is_active=True)
    form = InventoryAdjustmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        change = form.cleaned_data["quantity_delta"]
        if item.quantity + change < 0:
            form.add_error("quantity_delta", "This change would make stock negative.")
        else:
            with transaction.atomic():
                locked_item = InventoryItem.objects.select_for_update().get(pk=item.pk)
                if locked_item.quantity + change < 0:
                    form.add_error("quantity_delta", "This change would make stock negative.")
                else:
                    locked_item.quantity += change
                    locked_item.save(update_fields=["quantity", "updated_at"])
                    InventoryMovement.objects.create(
                        item=locked_item,
                        quantity_delta=change,
                        reason=form.cleaned_data["reason"],
                        recorded_by=request.user,
                    )
                    messages.success(request, f"Stock was adjusted for {locked_item.name}.")
                    return redirect("operations:inventory")
    return render(request, "operations/inventory_adjust.html", {"form": form, "item": item})


@floor_manager_required
def floor(request):
    today = timezone.localdate()
    visit_date = parse_date(request.GET.get("date", "")) or today
    context = _floor_context(visit_date, today)
    context["floor_refresh_url"] = reverse("operations:floor_snapshot")
    return render(request, "operations/floor.html", context)


def _floor_context(visit_date, today=None):
    today = today or timezone.localdate()
    now = timezone.now()
    status_time = timezone.localtime(now).time()
    active_seats = list(Seat.objects.all().order_by("zone", "code"))
    bookings = list(
        Reservation.objects.filter(visit_date=visit_date)
        .select_related("customer", "seat")
        .order_by("start_time", "created_at")
    )
    holds = list(
        SeatHold.objects.filter(visit_date=visit_date, expires_at__gt=now)
        .select_related("customer", "held_by", "seat")
        .order_by("expires_at")
    )
    seat_assignments = {}
    current_assignments = {}
    seat_holds = {}
    current_holds = {}
    blocking_statuses = {Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN}
    for booking in bookings:
        if booking.seat_id and booking.status in blocking_statuses:
            seat_assignments.setdefault(booking.seat_id, []).append(booking)
            if (
                not booking.start_time
                or not booking.end_time
                or booking.start_time <= status_time < booking.end_time
            ):
                current_assignments.setdefault(booking.seat_id, []).append(booking)
    for hold in holds:
        seat_holds.setdefault(hold.seat_id, []).append(hold)
        if hold.start_time <= status_time < hold.end_time:
            current_holds.setdefault(hold.seat_id, []).append(hold)

    seat_rows = []
    for seat in active_seats:
        current_bookings = current_assignments.get(seat.pk, [])
        if not seat.is_active:
            state = "off"
        elif seat.needs_cleaning:
            state = "cleaning"
        elif any(booking.status == Reservation.Status.CHECKED_IN for booking in current_bookings):
            state = "occupied"
        elif current_bookings or current_holds.get(seat.pk):
            state = "reserved"
        else:
            state = "open"
        seat_rows.append({
            "seat": seat,
            "bookings": seat_assignments.get(seat.pk, []),
            "holds": seat_holds.get(seat.pk, []),
            "current_holds": current_holds.get(seat.pk, []),
            "state": state,
        })

    state_counts = {
        state: sum(row["state"] == state for row in seat_rows)
        for state in ("open", "reserved", "occupied", "cleaning", "off")
    }
    time_label = "now" if visit_date == today else "at selected time"
    floor_metrics = [
        {"key": "open", "label": f"Open {time_label}", "count": state_counts["open"]},
        {"key": "reserved", "label": f"Reserved {time_label}", "count": state_counts["reserved"]},
        {"key": "occupied", "label": f"Occupied {time_label}", "count": state_counts["occupied"]},
        {"key": "cleaning", "label": "Needs cleaning", "count": state_counts["cleaning"]},
        {"key": "off", "label": "Out of service", "count": state_counts["off"]},
    ]

    booking_rows = []
    for booking in bookings:
        start_at = (
            timezone.make_aware(datetime.combine(booking.visit_date, booking.start_time))
            if booking.start_time else None
        )
        end_at = (
            timezone.make_aware(datetime.combine(booking.visit_date, booking.end_time))
            if booking.end_time else None
        )
        no_show_eligible = bool(
            booking.status in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}
            and start_at is not None
            and now >= start_at + NO_SHOW_GRACE
        )
        booking_rows.append({
            "reservation": booking,
            "form": SeatAssignmentForm(instance=booking)
            if booking.status in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED} else None,
            "start_at": start_at,
            "end_at": end_at,
            "end_timestamp": int(end_at.timestamp()) if end_at else "",
            "ending_soon": bool(
                end_at and booking.status == Reservation.Status.CHECKED_IN
                and 0 < (end_at - now).total_seconds() <= 1800
            ),
            "no_show_eligible": no_show_eligible,
        })
        if booking_rows[-1]["form"]:
            booking_rows[-1]["form"].fields["seat"].widget.attrs["data-floor-focus-key"] = (
                f"seat-select-{booking.pk}"
            )

    selected_time = timezone.make_aware(datetime.combine(visit_date, status_time))
    arrival_start = now if visit_date == today else selected_time
    arrival_end = arrival_start + timedelta(minutes=60)
    arrival_rows = [
        row for row in booking_rows
        if visit_date >= today
        and row["reservation"].status in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}
        and row["start_at"] is not None
        and arrival_start <= row["start_at"] <= arrival_end
    ]
    action_time = now if visit_date == today else selected_time
    action_rows = [
        row for row in booking_rows
        if row["reservation"].status == Reservation.Status.PENDING
        or row["no_show_eligible"]
        or (
            row["reservation"].status == Reservation.Status.CHECKED_IN
            and row["end_at"] is not None
            and row["end_at"] <= action_time
        )
    ]
    return {
        "seat_rows": seat_rows,
        "bookings": bookings,
        "booking_rows": booking_rows,
        "floor_metrics": floor_metrics,
        "status_time": status_time,
        "arrival_rows": arrival_rows,
        "arrival_start": arrival_start,
        "arrival_end": arrival_end,
        "action_rows": action_rows,
        "ending_soon_count": sum(row["ending_soon"] for row in booking_rows),
        "visit_date": visit_date,
        "today": today,
    }


@floor_manager_required
@require_GET
def floor_snapshot(request):
    today = timezone.localdate()
    visit_date = parse_date(request.GET.get("date", "")) or today
    context = _floor_context(visit_date, today)
    html = render_to_string("operations/_floor_live.html", context, request=request)
    return JsonResponse({"html": html})


def _floor_redirect(request):
    visit_date = parse_date(request.POST.get("date", ""))
    url = reverse("operations:floor")
    return f"{url}?date={visit_date.isoformat()}" if visit_date else url


@floor_manager_required
@require_POST
def assign_seat(request, pk):
    with transaction.atomic():
        reservation = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
        if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}:
            messages.error(request, "Only pending or confirmed reservations can receive a seat assignment.")
            return redirect(_floor_redirect(request))
        if reservation.visit_date < timezone.localdate():
            messages.error(request, "Past reservations cannot receive a new seat assignment.")
            return redirect(_floor_redirect(request))
        form = SeatAssignmentForm(request.POST, instance=reservation)
        if form.is_valid():
            seat_id = form.cleaned_data["seat"].pk
            Seat.objects.select_for_update().get(pk=seat_id)
            reservation = form.save(commit=False)
            reservation.assigned_by = request.user
            if reservation.status == Reservation.Status.PENDING:
                reservation.status = Reservation.Status.CONFIRMED
            try:
                with transaction.atomic():
                    reservation.save()
            except IntegrityError:
                messages.error(request, "That seat was assigned to another reservation. Refresh and choose an open seat.")
            else:
                messages.success(request, f"Seat {reservation.seat.code} assigned to {reservation.reference}.")
        else:
            messages.error(request, "Seat assignment failed: " + "; ".join(form.errors.get("seat", ["check the seat and party size"])))
    return redirect(_floor_redirect(request))


@floor_manager_required
@require_POST
def check_in_visit(request, pk):
    with transaction.atomic():
        reservation = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
        if reservation.status != Reservation.Status.CONFIRMED:
            messages.error(request, "Only a confirmed reservation can be checked in.")
        elif reservation.visit_date < timezone.localdate():
            messages.error(request, "Past reservations cannot be checked in.")
        elif not reservation.seat_id:
            messages.error(request, "Assign a seat before checking in this reservation.")
        else:
            try:
                reservation.status = Reservation.Status.CHECKED_IN
                reservation.assigned_by = request.user
                reservation.save(update_fields=["status", "assigned_by", "updated_at"])
            except IntegrityError:
                messages.error(request, "The seat changed during check-in. Refresh and try again.")
            else:
                messages.success(request, f"Reservation {reservation.reference} was checked in.")
    return redirect(_floor_redirect(request))


@floor_manager_required
@require_POST
def complete_visit(request, pk):
    with transaction.atomic():
        reservation = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
        if reservation.status != Reservation.Status.CHECKED_IN:
            messages.error(request, "Only a checked-in visit can be marked completed.")
        else:
            reservation.status = Reservation.Status.COMPLETED
            reservation.save(update_fields=["status", "updated_at"])
            if reservation.seat_id:
                reservation.seat.needs_cleaning = True
                reservation.seat.save(update_fields=["needs_cleaning"])
            messages.success(request, f"Visit {reservation.reference} was marked completed.")
    return redirect(_floor_redirect(request))


@floor_manager_required
@require_POST
def mark_no_show(request, pk):
    with transaction.atomic():
        reservation = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
        start_at = (
            timezone.make_aware(datetime.combine(reservation.visit_date, reservation.start_time))
            if reservation.start_time else None
        )
        if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}:
            messages.error(request, "Only a pending or confirmed reservation can be marked no-show.")
        elif reservation.visit_date < timezone.localdate():
            messages.error(request, "Past reservations cannot be marked no-show.")
        elif not start_at or timezone.now() < start_at + NO_SHOW_GRACE:
            messages.error(request, "The no-show grace period has not expired.")
        else:
            reservation.status = Reservation.Status.NO_SHOW
            reservation.assigned_by = request.user
            reservation.save(update_fields=["status", "assigned_by", "updated_at"])
            SeatHold.objects.filter(
                customer=reservation.customer,
                seat=reservation.seat,
                visit_date=reservation.visit_date,
            ).delete()
            messages.success(request, f"Reservation {reservation.reference} was marked no-show.")
    return redirect(_floor_redirect(request))


@floor_manager_required
@require_POST
def toggle_seat(request, pk):
    seat = get_object_or_404(Seat, pk=pk)
    if seat.needs_cleaning:
        seat.needs_cleaning = False
        seat.is_active = True
        seat.save(update_fields=["needs_cleaning", "is_active"])
        messages.success(request, f"{seat.code} is cleaned and available.")
        return redirect(_floor_redirect(request))
    if seat.is_active:
        blocking = seat.reservations.filter(
            visit_date__gte=timezone.localdate(),
            status__in=[Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN],
        ).exists()
        if blocking:
            messages.error(request, "This seat has an active reservation and cannot be taken out of service.")
            return redirect(_floor_redirect(request))
    seat.is_active = not seat.is_active
    seat.save(update_fields=["is_active"])
    messages.success(request, f"{seat.code} is now {'available' if seat.is_active else 'out of service'}.")
    return redirect(_floor_redirect(request))


@staff_required
def reports(request):
    today = timezone.localdate()
    raw_start, raw_end = request.GET.get("from", ""), request.GET.get("to", "")
    start = parse_date(raw_start) if raw_start else today.replace(day=1)
    end = parse_date(raw_end) if raw_end else today
    if raw_start and start is None:
        messages.warning(request, "The start date was invalid; the first day of this month is shown.")
        start = today.replace(day=1)
    if raw_end and end is None:
        messages.warning(request, "The end date was invalid; today is shown.")
        end = today
    if start > end:
        start, end = end, start
        messages.warning(request, "The date range was reversed, so the endpoints were swapped.")
    sales = Reservation.objects.filter(
        visit_date__range=(start, end), payment_status=Reservation.PaymentStatus.PAID
    ).aggregate(total=Sum("amount"), count=Count("id"))
    attendance_records = AttendanceRecord.objects.filter(work_date__range=(start, end)).select_related("staff_member").order_by("-work_date")
    customer_query = request.GET.get("customer", "").strip()
    customer_records = User.objects.filter(role=User.Role.CUSTOMER, is_active=True).annotate(
        reservation_count=Count("reservations", distinct=True)
    ).order_by("last_name", "first_name", "email")
    if customer_query:
        customer_records = customer_records.filter(
            Q(email__icontains=customer_query) | Q(first_name__icontains=customer_query) | Q(last_name__icontains=customer_query)
        )
    context = {
        "start": start,
        "end": end,
        "sales_total": sales["total"] or Decimal("0.00"),
        "paid_reservation_count": sales["count"],
        "attendance_records": attendance_records,
        "customer_records": customer_records[:100],
        "customer_query": customer_query,
        "inventory_items": InventoryItem.objects.filter(is_active=True).order_by("category", "name"),
        "low_stock_items": InventoryItem.objects.filter(is_active=True, quantity__lte=F("reorder_level")),
        "employee_count": _staff_user_queryset().count(),
        "customer_count": customer_records.count(),
    }
    return render(request, "operations/reports.html", context)

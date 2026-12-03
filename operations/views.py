from decimal import Decimal

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from accounts.access import floor_manager_required, staff_required
from accounts.models import Profile, User
from operations.forms import BalanceChangeForm, InventoryAdjustmentForm, InventoryItemForm, StaffSelfProfileForm
from operations.models import AttendanceRecord, InventoryItem, InventoryMovement, StaffProfile
from reservations.forms import SeatAssignmentForm, StaffReservationForm
from reservations.models import LoyaltyAccount, PassTransaction, Reservation, Seat
from reservations.services import record_loyalty_change, record_pass_change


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
    form = StaffReservationForm(
        request.POST or None,
        allow_seat=request.user.is_floor_manager or request.user.is_superuser,
    )
    if request.method == "POST" and form.is_valid():
        reservation = form.save(commit=False)
        if reservation.seat:
            reservation.assigned_by = request.user
        try:
            reservation.save()
        except IntegrityError:
            form.add_error("seat", "This seat is already reserved during that time.")
        else:
            messages.success(request, f"Reservation {reservation.reference} was created.")
            return redirect("operations:reservations")
    return render(request, "operations/reservation_form.html", {"form": form, "page_title": "Add reservation"})


@staff_required
def reservation_edit(request, pk):
    reservation = get_object_or_404(Reservation.objects.select_related("customer", "seat"), pk=pk)
    old_date, old_seat = reservation.visit_date, reservation.seat
    can_assign_seats = request.user.is_floor_manager or request.user.is_superuser
    form = StaffReservationForm(request.POST or None, instance=reservation, allow_seat=can_assign_seats)
    if request.method == "POST" and form.is_valid():
        reservation = form.save(commit=False)
        if not can_assign_seats:
            if reservation.visit_date != old_date:
                reservation.seat = None
                reservation.assigned_by = None
            else:
                reservation.seat = old_seat
        elif reservation.seat_id != (old_seat.pk if old_seat else None):
            reservation.assigned_by = request.user
        try:
            reservation.save()
        except IntegrityError:
            form.add_error("seat", "This seat is already reserved during that time.")
        else:
            messages.success(request, f"Reservation {reservation.reference} was updated.")
            return redirect("operations:reservations")
    return render(request, "operations/reservation_form.html", {"form": form, "page_title": f"Edit {reservation.reference}", "reservation": reservation})


@staff_required
@require_POST
def reservation_delete(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk)
    if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}:
        messages.error(request, "Only pending or confirmed reservations can be cancelled here.")
        return redirect("operations:reservations")
    reservation.status = Reservation.Status.CANCELLED
    reservation.save(update_fields=["status", "updated_at"])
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
    old_quantity = item.quantity
    form = InventoryItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        item = form.save()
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
    active_seats = Seat.objects.all().order_by("zone", "code")
    bookings = Reservation.objects.filter(
        visit_date=visit_date,
        status__in=[Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN],
    ).select_related("customer", "seat").order_by("created_at")
    seat_assignments = {}
    for booking in bookings:
        if booking.seat_id:
            seat_assignments.setdefault(booking.seat_id, []).append(booking)
    seat_rows = [{"seat": seat, "bookings": seat_assignments.get(seat.pk, [])} for seat in active_seats]
    booking_rows = [
        {"reservation": booking, "form": SeatAssignmentForm(instance=booking)}
        for booking in bookings
        if booking.status in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}
    ]
    return render(
        request,
        "operations/floor.html",
        {"seat_rows": seat_rows, "bookings": bookings, "booking_rows": booking_rows, "visit_date": visit_date, "today": today},
    )


@floor_manager_required
@require_POST
def assign_seat(request, pk):
    with transaction.atomic():
        reservation = get_object_or_404(Reservation.objects.select_for_update(), pk=pk)
        if reservation.status not in {Reservation.Status.PENDING, Reservation.Status.CONFIRMED}:
            messages.error(request, "Only pending or confirmed reservations can receive a seat assignment.")
            return redirect("operations:floor")
        if reservation.visit_date < timezone.localdate():
            messages.error(request, "Past reservations cannot receive a new seat assignment.")
            return redirect("operations:floor")
        form = SeatAssignmentForm(request.POST, instance=reservation)
        if form.is_valid():
            reservation = form.save(commit=False)
            reservation.assigned_by = request.user
            if reservation.status == Reservation.Status.PENDING:
                reservation.status = Reservation.Status.CONFIRMED
            try:
                reservation.save()
            except IntegrityError:
                messages.error(request, "That seat was assigned to another reservation. Refresh and choose an open seat.")
            else:
                messages.success(request, f"Seat {reservation.seat.code} assigned to {reservation.reference}.")
        else:
            messages.error(request, "Seat assignment failed: " + "; ".join(form.errors.get("seat", ["check the seat and party size"])))
    return redirect("operations:floor")


@floor_manager_required
@require_POST
def toggle_seat(request, pk):
    seat = get_object_or_404(Seat, pk=pk)
    if seat.is_active:
        blocking = seat.reservations.filter(
            visit_date__gte=timezone.localdate(),
            status__in=[Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN],
        ).exists()
        if blocking:
            messages.error(request, "This seat has an active reservation and cannot be taken out of service.")
            return redirect("operations:floor")
    seat.is_active = not seat.is_active
    seat.save(update_fields=["is_active"])
    messages.success(request, f"{seat.code} is now {'available' if seat.is_active else 'out of service'}.")
    return redirect("operations:floor")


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

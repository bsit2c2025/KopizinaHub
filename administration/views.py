from datetime import datetime, time
from decimal import Decimal

from django.contrib import messages
from django.db.models import Count, F, Q, Sum
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from accounts.models import User
from administration.access import superuser_required
from administration.forms import AdminCustomerForm, AdminEmployeeForm, AdminSeatForm
from operations.models import AttendanceRecord, InventoryItem, InventoryMovement
from reservations.models import (
    LoyaltyTransaction,
    PassTransaction,
    Reservation,
    Seat,
)


ACTIVE_RESERVATION_STATUSES = (
    Reservation.Status.PENDING,
    Reservation.Status.CONFIRMED,
    Reservation.Status.CHECKED_IN,
)
STAFF_ROLES = (User.Role.STAFF, User.Role.FLOOR_MANAGER)
TRANSACTION_TYPES = {
    "sale": "Recorded sale",
    "pass": "Flexible pass",
    "loyalty": "Loyalty points",
    "inventory": "Inventory movement",
}


def _date_range(request):
    today = timezone.localdate()
    raw_start = request.GET.get("from", "").strip()
    raw_end = request.GET.get("to", "").strip()
    start = parse_date(raw_start) if raw_start else today.replace(day=1)
    end = parse_date(raw_end) if raw_end else today
    if raw_start and start is None:
        messages.warning(request, "The start date was invalid; showing the first day of this month.")
        start = today.replace(day=1)
    if raw_end and end is None:
        messages.warning(request, "The end date was invalid; showing through today.")
        end = today
    if start > end:
        start, end = end, start
        messages.warning(request, "The date range was reversed, so the endpoints were swapped.")
    return start, end


def _page(request, queryset, per_page=25):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


@superuser_required
def dashboard(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)
    today_bookings = Reservation.objects.filter(visit_date=today)
    current_day_reservations = today_bookings.exclude(status=Reservation.Status.CANCELLED)
    month_sales = Reservation.objects.filter(
        visit_date__range=(month_start, today),
        payment_status=Reservation.PaymentStatus.PAID,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    today_sales = today_bookings.filter(
        payment_status=Reservation.PaymentStatus.PAID
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    active_seat_count = Seat.objects.filter(is_active=True).count()
    occupied_seat_count = current_day_reservations.filter(
        status__in=ACTIVE_RESERVATION_STATUSES,
        seat__isnull=False,
    ).count()
    status_totals = {
        row["status"]: row["total"]
        for row in today_bookings.order_by().values("status").annotate(total=Count("pk"))
    }
    status_rows = [
        {"label": label, "value": status_totals.get(value, 0)}
        for value, label in Reservation.Status.choices
    ]
    low_stock_items = InventoryItem.objects.filter(
        is_active=True,
        quantity__lte=F("reorder_level"),
    ).order_by("quantity", "name")
    upcoming_reservations = Reservation.objects.filter(
        visit_date__gte=today,
    ).exclude(status=Reservation.Status.CANCELLED).select_related(
        "customer", "seat"
    ).order_by("visit_date", "created_at")[:10]
    context = {
        "today": today,
        "month_start": month_start,
        "customer_count": User.objects.filter(role=User.Role.CUSTOMER).count(),
        "active_customer_count": User.objects.filter(role=User.Role.CUSTOMER, is_active=True).count(),
        "staff_count": User.objects.filter(role__in=STAFF_ROLES).count(),
        "active_staff_count": User.objects.filter(role__in=STAFF_ROLES, is_active=True).count(),
        "reservation_count": Reservation.objects.count(),
        "active_reservation_count": Reservation.objects.filter(status__in=ACTIVE_RESERVATION_STATUSES).count(),
        "inventory_count": InventoryItem.objects.count(),
        "seat_count": Seat.objects.count(),
        "today_reservations": current_day_reservations.count(),
        "pending_reservations": Reservation.objects.filter(status=Reservation.Status.PENDING).count(),
        "today_sales": today_sales,
        "month_sales": month_sales,
        "active_seat_count": active_seat_count,
        "occupied_seat_count": occupied_seat_count,
        "status_rows": status_rows,
        "low_stock_items": low_stock_items[:8],
        "low_stock_count": low_stock_items.count(),
        "upcoming_reservations": upcoming_reservations,
        "total_record_count": (
            Reservation.objects.count()
            + User.objects.filter(role__in=(User.Role.CUSTOMER, *STAFF_ROLES)).count()
            + InventoryItem.objects.count()
            + Seat.objects.count()
        ),
    }
    return render(request, "administration/dashboard.html", context)


@superuser_required
def customer_list(request):
    query = request.GET.get("q", "").strip()
    state = request.GET.get("state", "active")
    customers = User.objects.filter(role=User.Role.CUSTOMER).select_related("profile").annotate(
        reservation_count=Count("reservations", distinct=True),
    ).order_by("last_name", "first_name", "email")
    if state == "active":
        customers = customers.filter(is_active=True)
    elif state == "inactive":
        customers = customers.filter(is_active=False)
    else:
        state = "all"
    if query:
        customers = customers.filter(
            Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(profile__phone__icontains=query)
        )
    return render(request, "administration/customers.html", {
        "customers": _page(request, customers),
        "q": query,
        "state": state,
    })


@superuser_required
def customer_create(request):
    form = AdminCustomerForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        customer = form.save()
        messages.success(request, f"Customer account for {customer.email} was created.")
        return redirect("administration:customers")
    return render(request, "administration/account_form.html", {
        "form": form,
        "page_title": "Create customer",
        "record_type": "customer",
        "cancel_url": "administration:customers",
    })


@superuser_required
def customer_edit(request, pk):
    customer = get_object_or_404(User, pk=pk, role=User.Role.CUSTOMER)
    form = AdminCustomerForm(request.POST or None, instance=customer)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Customer account for {customer.email} was updated.")
        return redirect("administration:customers")
    return render(request, "administration/account_form.html", {
        "form": form,
        "page_title": f"Edit {customer.get_full_name() or customer.email}",
        "record_type": "customer",
        "cancel_url": "administration:customers",
        "customer": customer,
    })


@superuser_required
@require_POST
def customer_deactivate(request, pk):
    customer = get_object_or_404(User, pk=pk, role=User.Role.CUSTOMER)
    active_reservations = customer.reservations.filter(
        visit_date__gte=timezone.localdate(),
        status__in=ACTIVE_RESERVATION_STATUSES,
    ).exists()
    if active_reservations:
        messages.error(request, "Cancel or complete this customer’s upcoming reservations before deactivating the account.")
    else:
        customer.is_active = False
        customer.save(update_fields=["is_active"])
        messages.success(request, f"{customer.email} was deactivated; reservation and ledger history was retained.")
    return redirect("administration:customers")


@superuser_required
def employee_list(request):
    query = request.GET.get("q", "").strip()
    state = request.GET.get("state", "active")
    employees = User.objects.filter(role__in=STAFF_ROLES).select_related("staff_profile").order_by(
        "last_name", "first_name", "email"
    )
    if state == "active":
        employees = employees.filter(is_active=True)
    elif state == "inactive":
        employees = employees.filter(is_active=False)
    else:
        state = "all"
    if query:
        employees = employees.filter(
            Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(staff_profile__employee_code__icontains=query)
            | Q(staff_profile__job_title__icontains=query)
        )
    return render(request, "administration/employees.html", {
        "employees": _page(request, employees),
        "q": query,
        "state": state,
    })


@superuser_required
def employee_create(request):
    form = AdminEmployeeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        employee = form.save()
        messages.success(request, f"Staff account for {employee.email} was created.")
        return redirect("administration:employees")
    return render(request, "administration/account_form.html", {
        "form": form,
        "page_title": "Create staff account",
        "record_type": "employee",
        "cancel_url": "administration:employees",
    })


@superuser_required
def employee_edit(request, pk):
    employee = get_object_or_404(User, pk=pk, role__in=STAFF_ROLES)
    form = AdminEmployeeForm(request.POST or None, instance=employee)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Staff account for {employee.email} was updated.")
        return redirect("administration:employees")
    return render(request, "administration/account_form.html", {
        "form": form,
        "page_title": f"Edit {employee.get_full_name() or employee.email}",
        "record_type": "employee",
        "cancel_url": "administration:employees",
        "employee": employee,
    })


@superuser_required
@require_POST
def employee_deactivate(request, pk):
    employee = get_object_or_404(User, pk=pk, role__in=STAFF_ROLES)
    open_shift = AttendanceRecord.objects.filter(
        staff_member=employee,
        work_date=timezone.localdate(),
        clock_out__isnull=True,
    ).exists()
    if open_shift:
        messages.error(request, "Clock out this employee before deactivating the account.")
    else:
        employee.is_active = False
        employee.save(update_fields=["is_active"])
        messages.success(request, f"{employee.email} was deactivated; attendance history was retained.")
    return redirect("administration:employees")


@superuser_required
def seat_list(request):
    query = request.GET.get("q", "").strip()
    state = request.GET.get("state", "active")
    seats = Seat.objects.all().order_by("zone", "code")
    if state == "active":
        seats = seats.filter(is_active=True)
    elif state == "inactive":
        seats = seats.filter(is_active=False)
    else:
        state = "all"
    if query:
        seats = seats.filter(Q(code__icontains=query) | Q(description__icontains=query))
    return render(request, "administration/seats.html", {
        "seats": _page(request, seats),
        "q": query,
        "state": state,
    })


@superuser_required
def seat_create(request):
    form = AdminSeatForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Seat was created.")
        return redirect("administration:seats")
    return render(request, "administration/seat_form.html", {
        "form": form,
        "page_title": "Create seat",
        "cancel_url": "administration:seats",
    })


@superuser_required
def seat_edit(request, pk):
    seat = get_object_or_404(Seat, pk=pk)
    form = AdminSeatForm(request.POST or None, instance=seat)
    if request.method == "POST" and form.is_valid():
        will_deactivate = seat.is_active and not form.cleaned_data["is_active"]
        if will_deactivate and _seat_has_upcoming_assignments(seat):
            form.add_error("is_active", "Reassign or cancel upcoming reservations before taking this seat out of service.")
        else:
            form.save()
            messages.success(request, f"Seat {seat.code} was updated.")
            return redirect("administration:seats")
    return render(request, "administration/seat_form.html", {
        "form": form,
        "page_title": f"Edit seat {seat.code}",
        "cancel_url": "administration:seats",
        "seat": seat,
    })


def _seat_has_upcoming_assignments(seat):
    return seat.reservations.filter(
        visit_date__gte=timezone.localdate(),
        status__in=ACTIVE_RESERVATION_STATUSES,
    ).exists()


@superuser_required
@require_POST
def seat_deactivate(request, pk):
    seat = get_object_or_404(Seat, pk=pk)
    if _seat_has_upcoming_assignments(seat):
        messages.error(request, "Reassign or cancel upcoming reservations before taking this seat out of service.")
    else:
        seat.is_active = False
        seat.save(update_fields=["is_active"])
        messages.success(request, f"Seat {seat.code} was taken out of service; its reservation history was retained.")
    return redirect("administration:seats")


@superuser_required
def reports(request):
    start, end = _date_range(request)
    customer_query = request.GET.get("customer", "").strip()
    reservations = Reservation.objects.filter(visit_date__range=(start, end))
    sales = reservations.filter(payment_status=Reservation.PaymentStatus.PAID).aggregate(
        total=Sum("amount"),
        count=Count("pk"),
    )
    customers = User.objects.filter(role=User.Role.CUSTOMER, is_active=True).annotate(
        reservation_count=Count("reservations", distinct=True),
    ).order_by("last_name", "first_name", "email")
    if customer_query:
        customers = customers.filter(
            Q(email__icontains=customer_query)
            | Q(first_name__icontains=customer_query)
            | Q(last_name__icontains=customer_query)
        )
    attendance = AttendanceRecord.objects.filter(
        work_date__range=(start, end),
    ).select_related("staff_member").order_by("-work_date", "staff_member__email")
    inventory = InventoryItem.objects.filter(is_active=True).order_by("category", "name")
    status_totals = {
        row["status"]: row["total"]
        for row in reservations.order_by().values("status").annotate(total=Count("pk"))
    }
    employees = User.objects.filter(role__in=STAFF_ROLES, is_active=True).select_related(
        "staff_profile"
    ).annotate(
        attendance_count=Count(
            "attendance_records",
            filter=Q(attendance_records__work_date__range=(start, end)),
            distinct=True,
        ),
    ).order_by("last_name", "first_name", "email")
    active_customer_count = User.objects.filter(role=User.Role.CUSTOMER, is_active=True).count()
    context = {
        "start": start,
        "end": end,
        "customer_query": customer_query,
        "sales_total": sales["total"] or Decimal("0.00"),
        "paid_reservation_count": sales["count"],
        "reservation_count": reservations.count(),
        "status_rows": [
            {"label": label, "value": status_totals.get(value, 0)}
            for value, label in Reservation.Status.choices
        ],
        "inventory": inventory,
        "low_stock_items": inventory.filter(quantity__lte=F("reorder_level")),
        "customers": customers[:100],
        "customer_count": active_customer_count,
        "matched_customer_count": customers.count(),
        "employees": employees,
        "employee_count": employees.count(),
        "attendance": attendance[:200],
    }
    return render(request, "administration/reports.html", context)


@superuser_required
def transactions(request):
    start, end = _date_range(request)
    query = request.GET.get("q", "").strip()
    kind = request.GET.get("type", "all")
    if kind not in {"all", *TRANSACTION_TYPES}:
        kind = "all"
    entries = []

    if kind in {"all", "pass"}:
        pass_rows = PassTransaction.objects.filter(
            created_at__date__range=(start, end),
        ).select_related("wallet__customer", "reservation", "recorded_by").order_by("-created_at")
        if query:
            pass_rows = pass_rows.filter(
                Q(reason__icontains=query)
                | Q(wallet__customer__email__icontains=query)
                | Q(wallet__customer__first_name__icontains=query)
                | Q(wallet__customer__last_name__icontains=query)
                | Q(reservation__reference__icontains=query)
            )
        pass_rows = pass_rows[:200]
        entries.extend(_ledger_entry(
            transaction,
            "pass",
            transaction.wallet.customer,
            transaction.reason,
            transaction.delta,
            "visits",
            transaction.recorded_by,
            transaction.created_at,
        ) for transaction in pass_rows)

    if kind in {"all", "loyalty"}:
        loyalty_rows = LoyaltyTransaction.objects.filter(
            created_at__date__range=(start, end),
        ).select_related("account__customer", "reservation", "recorded_by").order_by("-created_at")
        if query:
            loyalty_rows = loyalty_rows.filter(
                Q(reason__icontains=query)
                | Q(account__customer__email__icontains=query)
                | Q(account__customer__first_name__icontains=query)
                | Q(account__customer__last_name__icontains=query)
                | Q(reservation__reference__icontains=query)
            )
        loyalty_rows = loyalty_rows[:200]
        entries.extend(_ledger_entry(
            transaction,
            "loyalty",
            transaction.account.customer,
            transaction.reason,
            transaction.delta,
            "points",
            transaction.recorded_by,
            transaction.created_at,
        ) for transaction in loyalty_rows)

    if kind in {"all", "inventory"}:
        movement_rows = InventoryMovement.objects.filter(
            created_at__date__range=(start, end),
        ).select_related("item", "recorded_by").order_by("-created_at")
        if query:
            movement_rows = movement_rows.filter(
                Q(item__name__icontains=query)
                | Q(item__sku__icontains=query)
                | Q(reason__icontains=query)
                | Q(recorded_by__email__icontains=query)
            )
        movement_rows = movement_rows[:200]
        entries.extend(_ledger_entry(
            movement,
            "inventory",
            movement.item.name,
            movement.reason,
            movement.quantity_delta,
            movement.item.unit,
            movement.recorded_by,
            movement.created_at,
        ) for movement in movement_rows)

    if kind in {"all", "sale"}:
        sale_rows = Reservation.objects.filter(
            visit_date__range=(start, end),
            payment_status=Reservation.PaymentStatus.PAID,
        ).select_related("customer").order_by("-visit_date", "-created_at")
        if query:
            sale_rows = sale_rows.filter(
                Q(reference__icontains=query)
                | Q(customer__email__icontains=query)
                | Q(customer__first_name__icontains=query)
                | Q(customer__last_name__icontains=query)
            )
        sale_rows = sale_rows[:200]
        for reservation in sale_rows:
            sort_key = timezone.make_aware(
                datetime.combine(reservation.visit_date, time.min),
                timezone.get_current_timezone(),
            )
            entries.append({
                "kind": "sale",
                "kind_label": TRANSACTION_TYPES["sale"],
                "party": reservation.customer.get_full_name() or reservation.customer.email,
                "description": f"Paid reservation {reservation.reference}",
                "amount": reservation.amount,
                "unit": "PHP",
                "recorded_by": "Payment recorder not tracked",
                "date_label": f"{reservation.visit_date} · visit date",
                "sort_key": sort_key,
                "is_positive": True,
            })

    entries.sort(key=lambda entry: entry["sort_key"], reverse=True)
    page = Paginator(entries, 40).get_page(request.GET.get("page"))
    return render(request, "administration/transactions.html", {
        "transactions": page,
        "start": start,
        "end": end,
        "q": query,
        "kind": kind,
        "type_choices": [(value, label) for value, label in TRANSACTION_TYPES.items()],
        "matched_count": len(entries),
        "sales_date_note": "Paid reservations are grouped by visit date because the system does not record a separate payment timestamp.",
    })


def _ledger_entry(record, kind, party, description, amount, unit, recorded_by, created_at):
    return {
        "kind": kind,
        "kind_label": TRANSACTION_TYPES[kind],
        "party": str(party),
        "description": description,
        "amount": amount,
        "unit": unit,
        "recorded_by": str(recorded_by) if recorded_by else "—",
        "date_label": timezone.localtime(created_at).strftime("%b %d, %Y · %I:%M %p"),
        "sort_key": created_at,
        "is_positive": amount >= 0,
    }

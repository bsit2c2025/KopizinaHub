from datetime import date, datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone

from reservations.models import Reservation, Seat, SeatHold
from reservations.rates import RATE_BY_CODE

OPEN_TIME = time(8, 0)
CLOSE_TIME = time(21, 0)
STUDENT_START = time(9, 0)
STUDENT_END = time(17, 0)
SLOT_STEP = timedelta(minutes=30)
HOLD_DURATION = timedelta(minutes=5)
ACTIVE_RESERVATION_STATUSES = (
    Reservation.Status.PENDING,
    Reservation.Status.CONFIRMED,
    Reservation.Status.CHECKED_IN,
)


def is_open_date(visit_date):
    return bool(visit_date and visit_date.weekday() < 6)


def end_time_for_rate(pass_type, start_time):
    rate = RATE_BY_CODE.get(pass_type)
    if not rate or not start_time:
        return None
    if rate.get("duration_minutes"):
        start = datetime.combine(date.min, start_time)
        return (start + timedelta(minutes=rate["duration_minutes"])).time()
    if pass_type in {Reservation.PassType.ALL_DAY, Reservation.PassType.ALL_DAY_GUARANTEED}:
        return CLOSE_TIME
    return None


def start_times_for_rate(pass_type, visit_date, now=None):
    rate = RATE_BY_CODE.get(pass_type)
    if not rate or not rate.get("reservable") or not is_open_date(visit_date):
        return []
    if pass_type == Reservation.PassType.STUDENT_3_HOUR and visit_date.weekday() > 4:
        return []

    if not rate.get("duration_minutes"):
        candidates = [OPEN_TIME]
    else:
        earliest = STUDENT_START if pass_type == Reservation.PassType.STUDENT_3_HOUR else OPEN_TIME
        latest = STUDENT_END if pass_type == Reservation.PassType.STUDENT_3_HOUR else CLOSE_TIME
        duration = timedelta(minutes=rate["duration_minutes"])
        latest_start = (datetime.combine(visit_date, latest) - duration).time()
        candidates = []
        current = datetime.combine(visit_date, earliest)
        while current.time() <= latest_start:
            candidates.append(current.time())
            current += SLOT_STEP

    now = now or timezone.localtime()
    if visit_date == timezone.localdate(now):
        current_time = timezone.localtime(now).time().replace(second=0, microsecond=0)
        candidates = [start for start in candidates if start > current_time]
    return candidates


def _interval_conflicts(start, end, item):
    """True when two visits overlap. A missing time occupies the whole open day."""
    if not start or not end:
        return False
    item_start = item.start_time or OPEN_TIME
    item_end = item.end_time or CLOSE_TIME
    return item_start < end and item_end > start


def _candidate_seats(pass_type, party_size):
    rate = RATE_BY_CODE.get(pass_type, {})
    seats = Seat.objects.filter(is_active=True, capacity__gte=party_size)
    if rate.get("seat_zone"):
        seats = seats.filter(zone=rate["seat_zone"])
    return seats


def _build_available_slots(pass_type, visit_date, party_size, now, reservations, holds, seats):
    slots = []
    for start in start_times_for_rate(pass_type, visit_date, now=timezone.localtime(now)):
        end = end_time_for_rate(pass_type, start)
        busy_ids = {
            booking.seat_id for booking in reservations if _interval_conflicts(start, end, booking)
        }
        busy_ids.update(hold.seat_id for hold in holds if _interval_conflicts(start, end, hold))
        slots.append(
            {
                "start": start,
                "end": end,
                "available_count": sum(seat.pk not in busy_ids for seat in seats),
            }
        )
    return slots


def available_slots_for_date(pass_type, visit_date, party_size=1, customer=None, exclude_reservation_id=None, now=None, hold_owner=None):
    if not is_open_date(visit_date):
        return []
    now = now or timezone.now()
    reservations = Reservation.objects.filter(
        visit_date=visit_date, status__in=ACTIVE_RESERVATION_STATUSES
    ).exclude(seat__isnull=True)
    if exclude_reservation_id not in (None, ""):
        reservations = reservations.exclude(pk=exclude_reservation_id)
    reservations = list(reservations.select_related("seat"))
    holds = list(
        SeatHold.objects.filter(visit_date=visit_date, expires_at__gt=now)
        .exclude(customer=customer, held_by=hold_owner or customer)
        .select_related("seat")
    )
    seats = list(_candidate_seats(pass_type, party_size))
    return _build_available_slots(pass_type, visit_date, party_size, now, reservations, holds, seats)


def seat_statuses(pass_type, visit_date, start_time, party_size=1, customer=None, exclude_reservation_id=None, now=None, hold_owner=None):
    now = now or timezone.now()
    end_time = end_time_for_rate(pass_type, start_time)
    reservations = Reservation.objects.filter(
        visit_date=visit_date, status__in=ACTIVE_RESERVATION_STATUSES
    ).exclude(seat__isnull=True)
    if exclude_reservation_id not in (None, ""):
        reservations = reservations.exclude(pk=exclude_reservation_id)
    reservations = list(reservations.select_related("seat"))
    holds = list(
        SeatHold.objects.filter(visit_date=visit_date, expires_at__gt=now).select_related("seat", "customer")
    )
    rate = RATE_BY_CODE.get(pass_type, {})
    states = []
    for seat in Seat.objects.all().order_by("zone", "code"):
        state = "open"
        booking = next(
            (item for item in reservations if item.seat_id == seat.pk and _interval_conflicts(start_time, end_time, item)),
            None,
        )
        matching_holds = [
            item for item in holds
            if item.seat_id == seat.pk and _interval_conflicts(start_time, end_time, item)
        ]
        own_hold = next(
            (
                item for item in matching_holds
                if item.customer_id == getattr(customer, "pk", None)
                and item.held_by_id == getattr(hold_owner or customer, "pk", None)
            ),
            None,
        )
        competing_hold = any(item is not own_hold for item in matching_holds)
        if not seat.is_active:
            state = "inactive"
        elif seat.capacity < party_size or (rate.get("seat_zone") and seat.zone != rate["seat_zone"]):
            state = "unavailable"
        elif booking:
            state = "occupied"
        elif competing_hold:
            state = "held"
        elif own_hold:
            state = "yours"
        states.append({"seat": seat, "state": state})
    return states


def month_available_days(pass_type, year, month, party_size=1, customer=None, exclude_reservation_id=None, now=None, hold_owner=None):
    first = date(year, month, 1)
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    last = next_month - timedelta(days=1)
    now = now or timezone.now()
    today = timezone.localdate(now)
    available = {}
    visit_dates = []
    for day_number in range(1, last.day + 1):
        visit_date = date(year, month, day_number)
        if visit_date < today or not is_open_date(visit_date):
            available[visit_date.isoformat()] = False
        else:
            visit_dates.append(visit_date)

    rate = RATE_BY_CODE.get(pass_type, {})
    if pass_type == Reservation.PassType.ALL_DAY and not rate.get("seat_guaranteed"):
        for visit_date in visit_dates:
            available[visit_date.isoformat()] = bool(
                start_times_for_rate(pass_type, visit_date, now=timezone.localtime(now))
            )
        return available
    if not visit_dates:
        return available

    reservations = Reservation.objects.filter(
        visit_date__range=(first, last), status__in=ACTIVE_RESERVATION_STATUSES
    ).exclude(seat__isnull=True)
    if exclude_reservation_id not in (None, ""):
        reservations = reservations.exclude(pk=exclude_reservation_id)
    reservations_by_date = {}
    for booking in reservations.select_related("seat"):
        reservations_by_date.setdefault(booking.visit_date, []).append(booking)

    holds = SeatHold.objects.filter(visit_date__range=(first, last), expires_at__gt=now)
    holds = holds.exclude(customer=customer, held_by=hold_owner or customer)
    holds_by_date = {}
    for hold in holds.select_related("seat"):
        holds_by_date.setdefault(hold.visit_date, []).append(hold)

    seats = list(_candidate_seats(pass_type, party_size))
    for visit_date in visit_dates:
        slots = _build_available_slots(
            pass_type,
            visit_date,
            party_size,
            now,
            reservations_by_date.get(visit_date, []),
            holds_by_date.get(visit_date, []),
            seats,
        )
        available[visit_date.isoformat()] = any(slot["available_count"] for slot in slots)
    return available

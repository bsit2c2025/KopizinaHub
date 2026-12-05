import secrets
import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from accounts.models import Profile
from reservations.rates import ALL_PASS_CHOICES, RATE_BY_CODE


def reservation_reference():
    return f"KPZ-{timezone.localdate():%y%m%d}-{secrets.token_hex(4).upper()}"


class Seat(models.Model):
    class Zone(models.TextChoices):
        WINDOW = "window", "Window seats"
        FOCUS = "focus", "Focus cubicles"
        GROUP = "group", "Shared tables"

    code = models.CharField(max_length=12, unique=True)
    zone = models.CharField(max_length=12, choices=Zone.choices)
    description = models.CharField(max_length=120, blank=True)
    capacity = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    needs_cleaning = models.BooleanField(default=False)
    maintenance_note = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["zone", "code"]

    def __str__(self):
        return f"{self.code} · {self.get_zone_display()}"


class Reservation(models.Model):
    class PassType(models.TextChoices):
        REGULAR_1_HOUR = "regular_1_hour", "1-Hour Stay"
        REGULAR_3_HOUR = "regular_3_hour", "3-Hour Bundle"
        REGULAR_5_HOUR = "regular_5_hour", "5-Hour Bundle"
        STUDENT_3_HOUR = "student_3_hour", "Student Bundle"
        BARKADA_3_HOUR = "barkada_3_hour", "Barkada Bundle"
        ALL_DAY = "all_day_flexible", "Flexible All-Day Access"
        ALL_DAY_GUARANTEED = "all_day_guaranteed", "Guaranteed All-Day Seat"
        WEEKLY_UNLIMITED = "weekly_unlimited", "Weekly Unli Access"
        MONTHLY_UNLIMITED = "monthly_unlimited", "Monthly Unli Access"
        UNLIMITED_2_MONTHS = "unlimited_2_months", "2-Month Unli Access"
        UNLIMITED_3_MONTHS = "unlimited_3_months", "3-Month Unli Access"
        UNLIMITED_4_MONTHS = "unlimited_4_months", "4-Month Unli Access"
        UNLIMITED_5_MONTHS = "unlimited_5_months", "5-Month Unli Access"
        LITERATI_ANNUAL = "literati_annual", "Kopizina Literati"
        HALF_DAY = "half_day", "Legacy half-day reservation"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        CONFIRMED = "confirmed", "Confirmed"
        CHECKED_IN = "checked_in", "Checked in"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        NO_SHOW = "no_show", "No-show"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Due at café"
        PAID = "paid", "Recorded as paid"

    class SeatingPreference(models.TextChoices):
        WINDOW = "window", "Window seat"
        FOCUS = "focus", "Focus cubicle"
        SHARED = "shared", "Shared table"
        ANY = "any", "Any available seat"

    reference = models.CharField(max_length=24, unique=True, default=reservation_reference, editable=False)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reservations",
        limit_choices_to={"role": "customer"},
    )
    visit_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    pass_type = models.CharField(max_length=24, choices=ALL_PASS_CHOICES, default=PassType.ALL_DAY)
    party_size = models.PositiveSmallIntegerField(default=1)
    seating_preference = models.CharField(
        max_length=12, choices=SeatingPreference.choices, default=SeatingPreference.ANY
    )
    seat = models.ForeignKey(Seat, on_delete=models.SET_NULL, null=True, blank=True, related_name="reservations")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(max_length=12, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    amount = models.DecimalField(max_digits=8, decimal_places=2, default="350.00")
    discount_amount = models.DecimalField(max_digits=8, decimal_places=2, default="0.00")
    customer_notes = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)
    staff_notes = models.TextField(blank=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seat_assignments",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["visit_date", "created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(party_size__gte=1) & Q(party_size__lte=8), name="reservation_party_size_range"),
            models.CheckConstraint(condition=Q(amount__gte=0), name="reservation_amount_nonnegative"),
        ]
        indexes = [
            models.Index(fields=["visit_date", "status"]),
            models.Index(fields=["customer", "visit_date"]),
            models.Index(fields=["seat", "visit_date", "start_time", "status"]),
        ]

    def clean(self):
        errors = {}
        blocking_statuses = [self.Status.PENDING, self.Status.CONFIRMED, self.Status.CHECKED_IN]
        rate = RATE_BY_CODE.get(self.pass_type)
        is_legacy = self.pass_type == self.PassType.HALF_DAY and self.pk
        if not rate and not is_legacy:
            errors["pass_type"] = "Choose a currently available coworking rate."
        elif rate and not rate.get("reservable"):
            errors["pass_type"] = "This multi-day pass or membership is not a single-visit reservation."
        elif rate and not is_legacy:
            self._validate_rate_rules(rate, errors)

        if self.seat_id and self.status in blocking_statuses:
            if not self.seat.is_active:
                errors["seat"] = "This seat is not currently available for assignment."
            if self.party_size and self.seat.capacity < self.party_size:
                errors["seat"] = "This seat cannot fit the full party."
            conflict = Reservation.objects.filter(
                seat_id=self.seat_id,
                visit_date=self.visit_date,
                status__in=blocking_statuses,
            )
            if self.start_time and self.end_time:
                conflict = conflict.filter(
                    Q(start_time__isnull=True)
                    | Q(end_time__isnull=True)
                    | Q(start_time__lt=self.end_time, end_time__gt=self.start_time)
                )
            if self.pk:
                conflict = conflict.exclude(pk=self.pk)
            if conflict.exists():
                errors["seat"] = "This seat is already held or reserved during that time."
        if errors:
            raise ValidationError(errors)

    def _validate_rate_rules(self, rate, errors):
        if not self.start_time or not self.end_time:
            errors["start_time"] = "Choose a start time from the available slots."
            return
        opening = time(8, 0)
        closing = time(21, 0)
        if self.start_time < opening or self.end_time > closing or self.end_time <= self.start_time:
            errors["start_time"] = "Choose a visit time within 8:00 AM–9:00 PM."
        if rate.get("duration_minutes") and self.visit_date:
            duration = datetime.combine(self.visit_date, self.end_time) - datetime.combine(self.visit_date, self.start_time)
            if duration != timedelta(minutes=rate["duration_minutes"]):
                errors["end_time"] = "The selected time does not match this rate’s duration."
        elif self.pass_type in {self.PassType.ALL_DAY, self.PassType.ALL_DAY_GUARANTEED}:
            if self.start_time != opening or self.end_time != closing:
                errors["start_time"] = "All-day access runs from 8:00 AM to 9:00 PM."
        if self.pass_type == self.PassType.STUDENT_3_HOUR and self.visit_date:
            if self.visit_date.weekday() > 4 or self.start_time < time(9, 0) or self.end_time > time(17, 0):
                errors["visit_date"] = "The Student Bundle is available Monday–Friday, within 9:00 AM–5:00 PM."
        if self.pass_type == self.PassType.BARKADA_3_HOUR:
            if self.party_size > 5:
                errors["party_size"] = "The Barkada Bundle covers up to five guests."
            if self.seat and self.seat.zone != Seat.Zone.GROUP:
                errors["seat"] = "Choose a group table for the Barkada Bundle."
        elif self.party_size != 1:
            errors["party_size"] = "This rate is for one guest. Choose the Barkada Bundle for a group."
        if self.visit_date and self.visit_date.weekday() == 6:
            errors["visit_date"] = "Kopizina is closed on Sundays. Choose Monday–Saturday."

    @property
    def is_active_booking(self):
        return self.status in {self.Status.PENDING, self.Status.CONFIRMED, self.Status.CHECKED_IN}

    @property
    def expected_amount(self):
        rate = RATE_BY_CODE.get(self.pass_type)
        if rate:
            return rate["amount"]
        if self.pass_type == self.PassType.HALF_DAY:
            return Decimal("220.00")
        return Decimal("0.00")

    def quote_for(self, customer=None):
        subtotal = self.expected_amount
        discount = Decimal("0.00")
        rate = RATE_BY_CODE.get(self.pass_type)
        profile = Profile.objects.filter(user_id=customer.pk).only("literati_expires_on").first() if customer else None
        if (
            rate
            and rate.get("literati_discount")
            and profile
            and profile.literati_expires_on
            and profile.literati_expires_on >= timezone.localdate()
        ):
            discount = (subtotal * Decimal("0.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {"subtotal": subtotal, "discount": discount, "total": subtotal - discount}

    @property
    def duration_minutes(self):
        rate = RATE_BY_CODE.get(self.pass_type, {})
        return rate.get("duration_minutes") or (780 if self.pass_type in {self.PassType.ALL_DAY, self.PassType.ALL_DAY_GUARANTEED} else None)

    def __str__(self):
        return f"{self.reference} · {self.customer} · {self.visit_date}"


class SeatHold(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reservation_seat_holds")
    held_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_reservation_seat_holds")
    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name="temporary_holds")
    visit_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    pass_type = models.CharField(max_length=24)
    party_size = models.PositiveSmallIntegerField(default=1)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["seat", "visit_date", "start_time", "expires_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["customer", "held_by"], name="unique_customer_seat_hold_owner"),
        ]

    @property
    def is_active(self):
        return self.expires_at > timezone.now()


class PassWallet(models.Model):
    customer = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pass_wallet")
    visits_remaining = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.customer.email}: {self.visits_remaining} visits"


class PassTransaction(models.Model):
    class Kind(models.TextChoices):
        ISSUE = "issue", "Pass issued"
        REDEEM = "redeem", "Visit redeemed"
        ADJUSTMENT = "adjustment", "Balance adjustment"

    wallet = models.ForeignKey(PassWallet, on_delete=models.CASCADE, related_name="transactions")
    delta = models.IntegerField()
    kind = models.CharField(max_length=12, choices=Kind.choices)
    reason = models.CharField(max_length=240)
    reservation = models.ForeignKey(Reservation, on_delete=models.SET_NULL, null=True, blank=True, related_name="pass_transactions")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="pass_transactions_recorded"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class LoyaltyAccount(models.Model):
    customer = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="loyalty_account")
    points_balance = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.customer.email}: {self.points_balance} points"


class LoyaltyTransaction(models.Model):
    account = models.ForeignKey(LoyaltyAccount, on_delete=models.CASCADE, related_name="transactions")
    delta = models.IntegerField()
    reason = models.CharField(max_length=240)
    reservation = models.ForeignKey(Reservation, on_delete=models.SET_NULL, null=True, blank=True, related_name="loyalty_transactions")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="loyalty_transactions_recorded"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

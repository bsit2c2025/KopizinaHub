from django.db import models

# Create your models here.
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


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
    maintenance_note = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["zone", "code"]

    def __str__(self):
        return f"{self.code} · {self.get_zone_display()}"


class Reservation(models.Model):
    class PassType(models.TextChoices):
        ALL_DAY = "all_day", "Flexible all-day access"
        HALF_DAY = "half_day", "Weekend half-day"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        CONFIRMED = "confirmed", "Confirmed"
        CHECKED_IN = "checked_in", "Checked in"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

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
    pass_type = models.CharField(max_length=12, choices=PassType.choices, default=PassType.ALL_DAY)
    party_size = models.PositiveSmallIntegerField(default=1)
    seating_preference = models.CharField(
        max_length=12, choices=SeatingPreference.choices, default=SeatingPreference.ANY
    )
    seat = models.ForeignKey(Seat, on_delete=models.SET_NULL, null=True, blank=True, related_name="reservations")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(max_length=12, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    amount = models.DecimalField(max_digits=8, decimal_places=2, default="350.00")
    customer_notes = models.TextField(blank=True)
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
            models.UniqueConstraint(
                fields=["seat", "visit_date"],
                condition=Q(status__in=["pending", "confirmed", "checked_in"]) & Q(seat__isnull=False),
                name="unique_active_seat_per_visit_date",
            ),
        ]
        indexes = [models.Index(fields=["visit_date", "status"]), models.Index(fields=["customer", "visit_date"])]

    def clean(self):
        errors = {}
        blocking_statuses = [self.Status.PENDING, self.Status.CONFIRMED, self.Status.CHECKED_IN]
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
            if self.pk:
                conflict = conflict.exclude(pk=self.pk)
            if conflict.exists():
                errors["seat"] = "This seat already has an active reservation for that date."
        if errors:
            raise ValidationError(errors)

    @property
    def is_active_booking(self):
        return self.status in {self.Status.PENDING, self.Status.CONFIRMED, self.Status.CHECKED_IN}

    @property
    def expected_amount(self):
        return {self.PassType.ALL_DAY: "350.00", self.PassType.HALF_DAY: "220.00"}[self.pass_type]

    def __str__(self):
        return f"{self.reference} · {self.customer} · {self.visit_date}"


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

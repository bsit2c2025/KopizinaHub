from django.db import models

# Create your models here.
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def employee_code():
    return f"KPZ-{uuid.uuid4().hex[:8].upper()}"


def inventory_sku():
    return f"STK-{uuid.uuid4().hex[:10].upper()}"


class StaffProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="staff_profile")
    employee_code = models.CharField(max_length=16, unique=True, default=employee_code, editable=False)
    job_title = models.CharField(max_length=80, default="Team member")
    hired_on = models.DateField(default=timezone.localdate)
    contact_number = models.CharField(max_length=32, blank=True)

    class Meta:
        ordering = ["user__last_name", "user__first_name", "user__email"]

    def __str__(self):
        return f"{self.employee_code} · {self.user}"


class AttendanceRecord(models.Model):
    staff_member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_records")
    work_date = models.DateField(default=timezone.localdate)
    clock_in = models.DateTimeField(default=timezone.now)
    clock_out = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ["-work_date", "-clock_in"]
        constraints = [models.UniqueConstraint(fields=["staff_member", "work_date"], name="one_attendance_record_per_day")]

    @property
    def is_clocked_in(self):
        return self.clock_out is None

    @property
    def hours_display(self):
        if not self.clock_out:
            return ""
        hours = (self.clock_out - self.clock_in).total_seconds() / 3600
        return f"{hours:.2f} hours"

    def __str__(self):
        return f"{self.staff_member} · {self.work_date}"


class InventoryItem(models.Model):
    class Category(models.TextChoices):
        BEVERAGE = "beverage", "Beverage"
        FOOD = "food", "Food"
        SUPPLY = "supply", "Operating supply"

    sku = models.CharField(max_length=24, unique=True, default=inventory_sku, editable=False)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.SUPPLY)
    unit = models.CharField(max_length=24, default="units")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    reorder_level = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "name"]

    @property
    def is_low_stock(self):
        return self.quantity <= self.reorder_level

    def __str__(self):
        return f"{self.name} ({self.sku})"


class InventoryMovement(models.Model):
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name="movements")
    quantity_delta = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=240)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="inventory_movements"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.item.name}: {self.quantity_delta:+} {self.item.unit}"

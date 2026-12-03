from django.test import TestCase

# Create your tests here.
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from operations.models import AttendanceRecord, InventoryItem, InventoryMovement
from reservations.models import Reservation, Seat


class PageRenderingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user(
            email="member@example.test", password="FocusSeat!2026#", first_name="Taylor", last_name="Member"
        )
        cls.staff = User.objects.create_user(
            email="staff@example.test", password="FocusSeat!2026#", role=User.Role.STAFF, first_name="Sam", last_name="Staff"
        )
        cls.manager = User.objects.create_user(
            email="manager@example.test", password="FocusSeat!2026#", role=User.Role.FLOOR_MANAGER
        )
        cls.superuser = User.objects.create_superuser(email="admin@example.test", password="FocusSeat!2026#")
        cls.booking = Reservation.objects.create(
            customer=cls.customer,
            visit_date=timezone.localdate() + timedelta(days=2),
            seating_preference=Reservation.SeatingPreference.FOCUS,
        )
        cls.item = InventoryItem.objects.create(
            name="Coffee beans",
            category=InventoryItem.Category.BEVERAGE,
            unit="kg",
            quantity=Decimal("2.00"),
            reorder_level=Decimal("3.00"),
        )
        cls.seat = Seat.objects.get(code="F2")

    def assert_pages_render(self, route_names):
        for name, args in route_names:
            with self.subTest(route=name):
                response = self.client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 200, response.content[:500])

    def test_guest_pages_render(self):
        self.assert_pages_render(
            [("core:home", None), ("accounts:signup", None), ("accounts:login", None)]
        )

    def test_customer_pages_render(self):
        self.client.force_login(self.customer)
        self.assert_pages_render(
            [
                ("profile", None),
                ("profile_edit", None),
                ("accounts:password_change", None),
                ("reservations:list", None),
                ("reservations:create", None),
            ]
        )

    def test_staff_pages_render(self):
        self.client.force_login(self.staff)
        self.assert_pages_render(
            [
                ("operations:dashboard", None),
                ("operations:reservations", None),
                ("operations:reservation_create", None),
                ("operations:reservation_edit", [self.booking.pk]),
                ("operations:customers", None),
                ("operations:customer_detail", [self.customer.pk]),
                ("operations:employees", None),
                ("operations:staff_profile", None),
                ("operations:attendance", None),
                ("operations:inventory", None),
                ("operations:inventory_create", None),
                ("operations:inventory_edit", [self.item.pk]),
                ("operations:inventory_adjust", [self.item.pk]),
                ("operations:reports", None),
            ]
        )

    def test_floor_manager_and_admin_pages_render(self):
        self.client.force_login(self.manager)
        self.assert_pages_render([("operations:floor", None)])
        self.client.force_login(self.superuser)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)


class StaffWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            email="worker@example.test", password="FocusSeat!2026#", role=User.Role.STAFF
        )
        cls.customer = User.objects.create_user(email="member@example.test", password="FocusSeat!2026#")
        cls.item = InventoryItem.objects.create(
            name="Tea leaves",
            category=InventoryItem.Category.BEVERAGE,
            unit="kg",
            quantity=Decimal("2.00"),
            reorder_level=Decimal("1.00"),
        )

    def test_staff_can_clock_in_and_out(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("operations:attendance_action"), {"action": "clock_in"})
        record = AttendanceRecord.objects.get(staff_member=self.staff, work_date=timezone.localdate())
        self.assertIsNone(record.clock_out)
        self.client.post(reverse("operations:attendance_action"), {"action": "clock_out"})
        record.refresh_from_db()
        self.assertIsNotNone(record.clock_out)

    def test_staff_stock_adjustment_is_saved_with_a_movement_record(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("operations:inventory_adjust", args=[self.item.pk]),
            {"quantity_delta": "1.50", "reason": "Supplier delivery"},
        )
        self.assertRedirects(response, reverse("operations:inventory"))
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, Decimal("3.50"))
        movement = InventoryMovement.objects.get(item=self.item)
        self.assertEqual(movement.quantity_delta, Decimal("1.50"))
        self.assertEqual(movement.recorded_by, self.staff)

    def test_staff_cannot_reduce_inventory_below_zero(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("operations:inventory_adjust", args=[self.item.pk]),
            {"quantity_delta": "-3.00", "reason": "Invalid count"},
        )
        self.assertEqual(response.status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, Decimal("2.00"))
        self.assertFalse(InventoryMovement.objects.filter(item=self.item).exists())

    def test_customer_cannot_use_staff_inventory_tools(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("operations:inventory"))
        self.assertEqual(response.status_code, 403)

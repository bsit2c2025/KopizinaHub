import json
from datetime import datetime, time, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from operations.models import AttendanceRecord, InventoryItem, InventoryMovement
from reservations.models import Reservation, Seat, SeatHold


class StaffBookingTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            email="booking-manager@example.test", password="FocusSeat!2026#", role=User.Role.FLOOR_MANAGER
        )
        self.customer = User.objects.create_user(email="booking-customer@example.test", password="FocusSeat!2026#")
        self.visit_date = timezone.localdate() + timedelta(days=3)
        while self.visit_date.weekday() == 6:
            self.visit_date += timedelta(days=1)
        self.seat = Seat.objects.create(code="B9", zone=Seat.Zone.FOCUS, capacity=1)

    def test_manager_can_create_a_staged_reservation_for_selected_customer(self):
        self.client.force_login(self.manager)
        page = self.client.get(reverse("operations:reservation_create"))
        self.assertContains(page, 'data-booking-stage="customer"')
        self.assertContains(page, 'data-booking-stage="review"')
        self.assertContains(page, 'data-time-selection-summary')
        self.assertContains(page, 'data-time-slots')
        hold_response = self.client.post(
            reverse("operations:reservation_hold"),
            data=json.dumps({
                "customer_id": self.customer.pk,
                "pass_type": Reservation.PassType.REGULAR_1_HOUR,
                "date": self.visit_date.isoformat(),
                "start_time": "09:00",
                "party_size": 1,
                "seat_id": self.seat.pk,
            }),
            content_type="application/json",
        )
        self.assertEqual(hold_response.status_code, 200, hold_response.content)
        response = self.client.post(reverse("operations:reservation_create"), {
            "customer": self.customer.pk,
            "visit_date": self.visit_date.isoformat(),
            "pass_type": Reservation.PassType.REGULAR_1_HOUR,
            "start_time": "09:00",
            "end_time": "10:00",
            "party_size": 1,
            "seat": self.seat.pk,
            "hold_token": hold_response.json()["token"],
            "status": Reservation.Status.CONFIRMED,
            "payment_status": Reservation.PaymentStatus.PAID,
            "customer_notes": "",
            "staff_notes": "Confirmed at front desk.",
        })
        booking = Reservation.objects.get(customer=self.customer)
        self.assertRedirects(response, reverse("operations:reservations"))
        self.assertEqual(booking.status, Reservation.Status.CONFIRMED)
        self.assertEqual(booking.payment_status, Reservation.PaymentStatus.PAID)
        self.assertEqual(booking.amount, Decimal("50.00"))
        self.assertEqual(booking.assigned_by, self.manager)
        self.assertFalse(SeatHold.objects.filter(customer=self.customer, held_by=self.manager).exists())

    def test_staff_hold_does_not_replace_customer_hold(self):
        self.client.force_login(self.customer)
        customer_hold = self.client.post(
            reverse("reservations:hold"),
            data=json.dumps({
                "pass_type": Reservation.PassType.REGULAR_1_HOUR,
                "date": self.visit_date.isoformat(),
                "start_time": "09:00",
                "party_size": 1,
                "seat_id": self.seat.pk,
            }),
            content_type="application/json",
        )
        self.assertEqual(customer_hold.status_code, 200, customer_hold.content)
        staff_seat = Seat.objects.create(code="B10", zone=Seat.Zone.FOCUS, capacity=1)
        self.client.force_login(self.manager)
        staff_hold = self.client.post(
            reverse("operations:reservation_hold"),
            data=json.dumps({
                "customer_id": self.customer.pk,
                "pass_type": Reservation.PassType.REGULAR_1_HOUR,
                "date": self.visit_date.isoformat(),
                "start_time": "09:00",
                "party_size": 1,
                "seat_id": staff_seat.pk,
            }),
            content_type="application/json",
        )
        self.assertEqual(staff_hold.status_code, 200, staff_hold.content)
        self.assertEqual(SeatHold.objects.filter(customer=self.customer).count(), 2)

    def test_staff_and_customer_holds_cannot_claim_the_same_seat(self):
        payload = {
            "pass_type": Reservation.PassType.REGULAR_1_HOUR,
            "date": self.visit_date.isoformat(),
            "start_time": "09:00",
            "party_size": 1,
            "seat_id": self.seat.pk,
        }
        self.client.force_login(self.customer)
        customer_hold = self.client.post(
            reverse("reservations:hold"), data=json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(customer_hold.status_code, 200, customer_hold.content)
        self.client.force_login(self.manager)
        staff_hold = self.client.post(
            reverse("operations:reservation_hold"),
            data=json.dumps({**payload, "customer_id": self.customer.pk}),
            content_type="application/json",
        )
        self.assertEqual(staff_hold.status_code, 409)
        staff_seat = Seat.objects.create(code="B11", zone=Seat.Zone.FOCUS, capacity=1)
        payload["seat_id"] = staff_seat.pk
        self.assertEqual(
            self.client.post(
                reverse("operations:reservation_hold"),
                data=json.dumps({**payload, "customer_id": self.customer.pk}),
                content_type="application/json",
            ).status_code,
            200,
        )
        self.client.force_login(self.customer)
        self.assertEqual(
            self.client.post(
                reverse("reservations:hold"), data=json.dumps(payload), content_type="application/json"
            ).status_code,
            409,
        )

    def test_regular_staff_cannot_use_on_behalf_booking_apis(self):
        staff = User.objects.create_user(
            email="booking-staff@example.test", password="FocusSeat!2026#", role=User.Role.STAFF
        )
        self.client.force_login(staff)
        response = self.client.get(reverse("operations:reservation_availability"), {
            "customer_id": self.customer.pk,
            "pass_type": Reservation.PassType.REGULAR_1_HOUR,
            "month": self.visit_date.strftime("%Y-%m"),
        })
        self.assertEqual(response.status_code, 403)


class FloorBoardTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(
            email="floor-manager@example.test", password="FocusSeat!2026#", role=User.Role.FLOOR_MANAGER
        )
        self.customer = User.objects.create_user(email="floor-customer@example.test", password="FocusSeat!2026#")
        self.visit_date = timezone.localdate() + timedelta(days=2)
        while self.visit_date.weekday() == 6:
            self.visit_date += timedelta(days=1)
        self.booking = Reservation.objects.create(
            customer=self.customer,
            visit_date=self.visit_date,
            pass_type=Reservation.PassType.REGULAR_3_HOUR,
            start_time=time(9, 0),
            end_time=time(12, 0),
            status=Reservation.Status.CHECKED_IN,
        )

    def test_floor_board_shows_current_capacity_arrivals_and_pending_actions(self):
        Seat.objects.update(is_active=False)
        open_seat = Seat.objects.create(code="FMOPEN", zone=Seat.Zone.FOCUS, capacity=1)
        reserved_seat = Seat.objects.create(code="FMRES", zone=Seat.Zone.FOCUS, capacity=1)
        occupied_seat = Seat.objects.create(code="FMOCC", zone=Seat.Zone.FOCUS, capacity=1)
        held_seat = Seat.objects.create(code="FMHOLD", zone=Seat.Zone.FOCUS, capacity=1)
        Seat.objects.create(code="FMOFF", zone=Seat.Zone.FOCUS, capacity=1, is_active=False)

        self.booking.seat = occupied_seat
        self.booking.save(update_fields=["seat", "updated_at"])
        pending = Reservation.objects.create(
            customer=self.customer,
            visit_date=self.visit_date,
            pass_type=Reservation.PassType.REGULAR_1_HOUR,
            start_time=time(10, 30),
            end_time=time(11, 30),
            seat=reserved_seat,
            customer_notes="Quiet seat requested.",
            status=Reservation.Status.PENDING,
        )
        fixed_now = timezone.make_aware(datetime.combine(self.visit_date, time(10, 0)))
        SeatHold.objects.create(
            customer=self.customer,
            held_by=self.manager,
            seat=held_seat,
            visit_date=self.visit_date,
            start_time=time(10, 0),
            end_time=time(11, 0),
            pass_type=Reservation.PassType.REGULAR_1_HOUR,
            party_size=1,
            expires_at=fixed_now + timedelta(minutes=5),
        )
        self.client.force_login(self.manager)

        with patch("operations.views.timezone.now", return_value=fixed_now):
            response = self.client.get(reverse("operations:floor"), {"date": self.visit_date.isoformat()})
            snapshot = self.client.get(
                reverse("operations:floor_snapshot"),
                {"date": self.visit_date.isoformat()},
            )

        self.assertEqual(response.status_code, 200)
        metrics = {row["key"]: row["count"] for row in response.context["floor_metrics"]}
        self.assertEqual(
            metrics,
            {
                "open": 2,
                "reserved": 1,
                "occupied": 1,
                "cleaning": 0,
                "off": Seat.objects.count() - 4,
            },
        )
        self.assertContains(response, "Arriving next")
        self.assertContains(response, pending.reference)
        self.assertContains(response, "Assign and confirm")
        self.assertContains(response, "Quiet seat requested.")
        self.assertContains(response, "Temporary hold")
        self.assertEqual(snapshot.status_code, 200)
        self.assertIn("floor-counts", snapshot.json()["html"])
        self.assertIn(pending.reference, snapshot.json()["html"])

    def test_floor_snapshot_includes_ending_soon_visit_and_completion_action(self):
        self.client.force_login(self.manager)
        fixed_now = timezone.make_aware(datetime.combine(self.visit_date, time(11, 40)))
        self.booking.end_time = time(12, 0)
        self.booking.save(update_fields=["end_time"])
        with patch("operations.views.timezone.now", return_value=fixed_now):
            response = self.client.get(reverse("operations:floor_snapshot"), {"date": self.visit_date.isoformat()})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Ending soon", response.json()["html"])
        self.assertIn("Mark completed", response.json()["html"])
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.CHECKED_IN)

    def test_manager_can_manually_complete_checked_in_visit(self):
        self.client.force_login(self.manager)
        seat = Seat.objects.create(code="FMCLEAN", zone=Seat.Zone.FOCUS, capacity=1)
        self.booking.seat = seat
        self.booking.save(update_fields=["seat", "updated_at"])
        response = self.client.post(
            reverse("operations:complete_visit", args=[self.booking.pk]),
            {"date": self.visit_date.isoformat()},
        )
        self.assertRedirects(response, f"{reverse('operations:floor')}?date={self.visit_date.isoformat()}")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.COMPLETED)
        seat.refresh_from_db()
        self.assertTrue(seat.needs_cleaning)

    def test_manager_can_release_cleaned_seat(self):
        seat = Seat.objects.create(code="FMCLN", zone=Seat.Zone.FOCUS, capacity=1, needs_cleaning=True)
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("operations:toggle_seat", args=[seat.pk]),
            {"date": self.visit_date.isoformat()},
        )
        self.assertRedirects(response, f"{reverse('operations:floor')}?date={self.visit_date.isoformat()}")
        seat.refresh_from_db()
        self.assertTrue(seat.is_active)
        self.assertFalse(seat.needs_cleaning)

    def test_manager_can_mark_confirmed_reservation_no_show_after_grace(self):
        seat = Seat.objects.create(code="FMNO", zone=Seat.Zone.FOCUS, capacity=1)
        self.booking.status = Reservation.Status.CONFIRMED
        self.booking.seat = seat
        self.booking.start_time = time(9, 0)
        self.booking.end_time = time(12, 0)
        self.booking.save(update_fields=["status", "seat", "start_time", "end_time", "updated_at"])
        self.client.force_login(self.manager)
        fixed_now = timezone.make_aware(datetime.combine(self.visit_date, time(9, 16)))

        with patch("operations.views.timezone.now", return_value=fixed_now):
            page = self.client.get(reverse("operations:floor"), {"date": self.visit_date.isoformat()})
            response = self.client.post(
                reverse("operations:mark_no_show", args=[self.booking.pk]),
                {"date": self.visit_date.isoformat()},
            )

        self.assertContains(page, "Mark no-show")
        self.assertRedirects(response, f"{reverse('operations:floor')}?date={self.visit_date.isoformat()}")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.NO_SHOW)

    def test_no_show_is_rejected_during_grace_period(self):
        self.booking.status = Reservation.Status.CONFIRMED
        self.booking.start_time = time(9, 0)
        self.booking.save(update_fields=["status", "start_time", "updated_at"])
        self.client.force_login(self.manager)
        fixed_now = timezone.make_aware(datetime.combine(self.visit_date, time(9, 10)))

        with patch("operations.views.timezone.now", return_value=fixed_now):
            response = self.client.post(
                reverse("operations:mark_no_show", args=[self.booking.pk]),
                {"date": self.visit_date.isoformat()},
            )

        self.assertRedirects(response, f"{reverse('operations:floor')}?date={self.visit_date.isoformat()}")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.CONFIRMED)

    def test_manager_cannot_complete_unchecked_in_reservation(self):
        self.booking.status = Reservation.Status.PENDING
        self.booking.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.manager)
        self.client.post(reverse("operations:complete_visit", args=[self.booking.pk]), {"date": self.visit_date.isoformat()})
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.PENDING)

    def test_manager_can_check_in_confirmed_reservation_with_assigned_seat(self):
        seat = Seat.objects.create(code="FMCHECK", zone=Seat.Zone.FOCUS, capacity=1)
        self.booking.status = Reservation.Status.CONFIRMED
        self.booking.seat = seat
        self.booking.save(update_fields=["status", "seat", "updated_at"])
        self.client.force_login(self.manager)

        floor_page = self.client.get(reverse("operations:floor"), {"date": self.visit_date.isoformat()})
        self.assertContains(floor_page, "Reassign seat")
        self.assertContains(floor_page, "Check in guest")

        response = self.client.post(
            reverse("operations:check_in_visit", args=[self.booking.pk]),
            {"date": self.visit_date.isoformat()},
        )

        self.assertRedirects(response, f"{reverse('operations:floor')}?date={self.visit_date.isoformat()}")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.CHECKED_IN)
        self.assertContains(
            self.client.get(reverse("operations:floor"), {"date": self.visit_date.isoformat()}),
            "Mark completed",
        )

    def test_confirmed_reservation_needs_a_seat_before_check_in(self):
        self.booking.status = Reservation.Status.CONFIRMED
        self.booking.seat = None
        self.booking.save(update_fields=["status", "seat", "updated_at"])
        self.client.force_login(self.manager)

        self.client.post(
            reverse("operations:check_in_visit", args=[self.booking.pk]),
            {"date": self.visit_date.isoformat()},
        )

        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.CONFIRMED)

    def test_regular_staff_cannot_check_in_reservation(self):
        staff = User.objects.create_user(
            email="floor-staff@example.test", password="FocusSeat!2026#", role=User.Role.STAFF
        )
        self.booking.status = Reservation.Status.CONFIRMED
        self.booking.save(update_fields=["status", "updated_at"])
        self.client.force_login(staff)

        response = self.client.post(
            reverse("operations:check_in_visit", args=[self.booking.pk]),
            {"date": self.visit_date.isoformat()},
        )

        self.assertEqual(response.status_code, 403)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Reservation.Status.CONFIRMED)

    def test_staff_reservation_list_shows_customer_cancellation_reason(self):
        self.booking.status = Reservation.Status.CANCELLED
        self.booking.cancellation_reason = "Plans changed; please release the seat."
        self.booking.save(update_fields=["status", "cancellation_reason", "updated_at"])
        self.client.force_login(self.manager)

        response = self.client.get(reverse("operations:reservations"), {"status": Reservation.Status.CANCELLED})

        self.assertContains(response, "Customer reason:")
        self.assertContains(response, self.booking.cancellation_reason)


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

    def test_customer_reservation_page_renders_guided_stages_and_fallback_submit(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("reservations:create"))
        for stage in ("rate", "visit", "seat", "review"):
            self.assertContains(response, f'data-booking-stage="{stage}"')
            self.assertContains(response, f'data-stage-jump="{stage}"')
        self.assertContains(response, "booking.js?v=seat-map-20261207-r5")
        self.assertContains(response, 'data-booking-submit-fallback')
        self.assertContains(response, "Back to date and time")
        self.assertContains(response, "Choose a seat by area")
        self.assertContains(response, 'data-seat-availability role="status" aria-live="polite"')
        self.assertContains(response, 'class="floor-seat__capacity"')

    def test_staff_pages_render(self):
        self.client.force_login(self.staff)
        dashboard = self.client.get(reverse("operations:dashboard"))
        self.assertNotContains(dashboard, ">Floor plan</a>")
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

    def test_regular_staff_reservation_form_has_grouped_available_times(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("operations:reservation_create"))
        self.assertContains(response, 'data-staff-time-picker')
        self.assertContains(response, "Available start times")
        self.assertContains(response, "Your selected time")
        self.assertContains(response, 'data-availability-url="/staff/reservations/time-slots/"')
        self.assertContains(response, "booking.css?v=grouped-times-1")
        self.assertContains(response, "staff-booking-times.js?v=grouped-times-1")

    def test_regular_staff_can_load_rate_based_start_times_and_end_time(self):
        visit_date = timezone.localdate() + timedelta(days=2)
        while visit_date.weekday() == 6:
            visit_date += timedelta(days=1)
        self.client.force_login(self.staff)
        response = self.client.get(reverse("operations:reservation_time_slots"), {
            "customer_id": self.customer.pk,
            "pass_type": Reservation.PassType.REGULAR_3_HOUR,
            "party_size": 1,
            "date": visit_date.isoformat(),
        })
        self.assertEqual(response.status_code, 200, response.content)
        selected = next(slot for slot in response.json()["slots"] if slot["start"] == "09:30")
        self.assertEqual(selected["end"], "12:30")

    def test_regular_staff_time_slot_endpoint_does_not_expose_seat_details(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("operations:reservation_time_slots"), {
            "customer_id": self.customer.pk,
            "pass_type": Reservation.PassType.REGULAR_1_HOUR,
            "date": (timezone.localdate() + timedelta(days=2)).isoformat(),
            "start_time": "09:00",
        })
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("seats", response.json())

    def test_floor_manager_and_admin_pages_render(self):
        self.client.force_login(self.manager)
        floor_page = self.client.get(reverse("operations:floor"))
        self.assertEqual(floor_page.status_code, 200)
        self.assertContains(floor_page, ">Floor plan</a>")
        self.assertContains(floor_page, "Refresh now")
        self.assertContains(floor_page, "every 60 seconds")
        self.client.force_login(self.superuser)
        admin_floor_page = self.client.get(reverse("operations:floor"))
        self.assertEqual(admin_floor_page.status_code, 200)
        self.assertContains(admin_floor_page, ">Floor plan</a>")
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)

    def assert_current_nav_link(self, response, href):
        self.assertContains(response, f'href="{href}" aria-current="page"')

    def test_customer_navigation_highlights_current_route_groups(self):
        self.client.force_login(self.customer)
        routes = [
            ("reservations:create", None, "/reservations/new/"),
            ("reservations:list", None, "/reservations/"),
            ("profile", None, "/profile/"),
            ("profile_edit", None, "/profile/"),
        ]
        for route, args, href in routes:
            with self.subTest(route=route):
                response = self.client.get(reverse(route, args=args))
                self.assertEqual(response.status_code, 200, response.content[:500])
                self.assert_current_nav_link(response, href)

    def test_staff_navigation_highlights_each_sidebar_section(self):
        self.client.force_login(self.staff)
        routes = [
            ("operations:dashboard", None, "/staff/"),
            ("operations:reservations", None, "/staff/reservations/"),
            ("operations:reservation_create", None, "/staff/reservations/"),
            ("operations:reservation_edit", [self.booking.pk], "/staff/reservations/"),
            ("operations:customers", None, "/staff/customers/"),
            ("operations:customer_detail", [self.customer.pk], "/staff/customers/"),
            ("operations:employees", None, "/staff/employees/"),
            ("operations:staff_profile", None, "/staff/profile/"),
            ("operations:attendance", None, "/staff/attendance/"),
            ("operations:inventory", None, "/staff/inventory/"),
            ("operations:inventory_create", None, "/staff/inventory/"),
            ("operations:inventory_edit", [self.item.pk], "/staff/inventory/"),
            ("operations:inventory_adjust", [self.item.pk], "/staff/inventory/"),
            ("operations:reports", None, "/staff/reports/"),
        ]
        for route, args, href in routes:
            with self.subTest(route=route):
                response = self.client.get(reverse(route, args=args))
                self.assertEqual(response.status_code, 200, response.content[:500])
                self.assert_current_nav_link(response, href)

    def test_floor_manager_and_admin_navigation_highlight_current_sections(self):
        self.client.force_login(self.manager)
        floor_response = self.client.get(reverse("operations:floor"))
        self.assert_current_nav_link(floor_response, "/staff/floor/")

        self.client.force_login(self.superuser)
        admin_routes = [
            ("administration:dashboard", "/admin/"),
            ("administration:customers", "/admin/customers/"),
            ("administration:employees", "/admin/employees/"),
            ("administration:seats", "/admin/seats/"),
            ("administration:reports", "/admin/reports/"),
            ("administration:transactions", "/admin/transactions/"),
        ]
        for route, href in admin_routes:
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertEqual(response.status_code, 200, response.content[:500])
                self.assert_current_nav_link(response, href)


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

    def test_staff_stock_edit_is_saved_with_a_movement_record(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("operations:inventory_edit", args=[self.item.pk]),
            {
                "name": "Tea leaves",
                "category": InventoryItem.Category.BEVERAGE,
                "unit": "kg",
                "quantity": "4.50",
                "reorder_level": "1.00",
                "is_active": "on",
                "stock_reason": "Corrected stock count",
            },
        )
        self.assertRedirects(response, reverse("operations:inventory"))
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, Decimal("4.50"))
        movement = InventoryMovement.objects.get(item=self.item)
        self.assertEqual(movement.quantity_delta, Decimal("2.50"))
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

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from django.urls import reverse

from accounts.models import User
from reservations.forms import StaffReservationForm
from reservations.models import Reservation, Seat


class CustomerReservationPrivacyTests(TestCase):
    def setUp(self):
        self.first_customer = User.objects.create_user(email="first@example.com", password="FocusSeat!2026#")
        self.second_customer = User.objects.create_user(email="second@example.com", password="FocusSeat!2026#")
        self.reservation = Reservation.objects.create(
            customer=self.second_customer,
            visit_date=timezone.localdate() + timedelta(days=2),
        )

    def test_customer_only_sees_own_reservations(self):
        self.client.force_login(self.first_customer)
        response = self.client.get(reverse("reservations:list"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.reservation.reference)

    def test_customer_cannot_cancel_another_customer_reservation(self):
        self.client.force_login(self.first_customer)
        response = self.client.post(reverse("reservations:cancel", args=[self.reservation.pk]))
        self.assertEqual(response.status_code, 404)
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.Status.PENDING)

    def test_customer_can_create_reservation_and_server_sets_customer(self):
        self.client.force_login(self.first_customer)
        response = self.client.post(
            reverse("reservations:create"),
            {
                "visit_date": (timezone.localdate() + timedelta(days=3)).isoformat(),
                "pass_type": Reservation.PassType.HALF_DAY,
                "party_size": 1,
                "seating_preference": Reservation.SeatingPreference.WINDOW,
                "customer_notes": "Near a window please.",
                "amount": "0.01",
                "status": Reservation.Status.CONFIRMED,
            },
        )
        self.assertRedirects(response, reverse("reservations:list"))
        booking = Reservation.objects.get(customer=self.first_customer)
        self.assertEqual(booking.amount, Decimal("220.00"))
        self.assertEqual(booking.status, Reservation.Status.PENDING)


class SeatAssignmentTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        self.manager = User.objects.create_user(
            email="manager@example.com", password="FocusSeat!2026#", role=User.Role.FLOOR_MANAGER
        )
        self.staff = User.objects.create_user(email="staff@example.com", password="FocusSeat!2026#", role=User.Role.STAFF)
        self.seat = Seat.objects.create(code="T1", zone=Seat.Zone.FOCUS, capacity=2)
        self.date = timezone.localdate() + timedelta(days=4)
        self.booking = Reservation.objects.create(customer=self.customer, visit_date=self.date, party_size=2)

    def test_staff_cannot_access_floor_assignment(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("operations:floor"))
        self.assertEqual(response.status_code, 403)

    def test_floor_manager_can_assign_seat(self):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("operations:assign_seat", args=[self.booking.pk]), {"seat": self.seat.pk})
        self.assertRedirects(response, reverse("operations:floor"))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.seat, self.seat)
        self.assertEqual(self.booking.status, Reservation.Status.CONFIRMED)
        self.assertEqual(self.booking.assigned_by, self.manager)

    def test_floor_manager_cannot_double_assign_a_seat_for_a_date(self):
        Reservation.objects.create(
            customer=self.customer,
            visit_date=self.date,
            party_size=1,
            seat=self.seat,
            status=Reservation.Status.CONFIRMED,
        )
        self.client.force_login(self.manager)
        response = self.client.post(reverse("operations:assign_seat", args=[self.booking.pk]), {"seat": self.seat.pk})
        self.assertRedirects(response, reverse("operations:floor"))
        self.booking.refresh_from_db()
        self.assertIsNone(self.booking.seat)

    def test_floor_manager_cannot_assign_a_cancelled_reservation(self):
        self.booking.status = Reservation.Status.CANCELLED
        self.booking.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.manager)
        self.client.post(reverse("operations:assign_seat", args=[self.booking.pk]), {"seat": self.seat.pk})
        self.booking.refresh_from_db()
        self.assertIsNone(self.booking.seat)

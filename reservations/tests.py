import json
import uuid
from datetime import time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile, User
from reservations.models import Reservation, Seat, SeatHold
from reservations.rates import RATE_BY_CODE


def next_open_date(days_ahead=2):
    target = timezone.localdate() + timedelta(days=days_ahead)
    while target.weekday() == 6:
        target += timedelta(days=1)
    return target


class CustomerReservationPrivacyTests(TestCase):
    def setUp(self):
        self.first_customer = User.objects.create_user(email="first@example.com", password="FocusSeat!2026#")
        self.second_customer = User.objects.create_user(email="second@example.com", password="FocusSeat!2026#")
        self.reservation = Reservation.objects.create(
            customer=self.second_customer,
            visit_date=next_open_date(),
            pass_type=Reservation.PassType.REGULAR_3_HOUR,
            start_time=time(9, 0),
            end_time=time(12, 0),
            amount=Decimal("140.00"),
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

    def test_customer_creates_a_rate_priced_pending_request_with_held_seat(self):
        self.client.force_login(self.first_customer)
        visit_date = next_open_date(3)
        seat = Seat.objects.create(code="W9", zone=Seat.Zone.WINDOW, capacity=1)
        hold_response = self.client.post(
            reverse("reservations:hold"),
            data=json.dumps({
                "pass_type": Reservation.PassType.REGULAR_1_HOUR,
                "date": visit_date.isoformat(),
                "start_time": "09:00",
                "party_size": 1,
                "seat_id": seat.pk,
            }),
            content_type="application/json",
        )
        self.assertEqual(hold_response.status_code, 200)
        hold_token = hold_response.json()["token"]
        response = self.client.post(
            reverse("reservations:create"),
            {
                "visit_date": visit_date.isoformat(),
                "pass_type": Reservation.PassType.REGULAR_1_HOUR,
                "start_time": "09:00",
                "end_time": "09:00",
                "party_size": 1,
                "seat": seat.pk,
                "hold_token": hold_token,
                "customer_notes": "Near a window please.",
                "amount": "0.01",
                "status": Reservation.Status.CONFIRMED,
            },
        )
        booking = Reservation.objects.get(customer=self.first_customer)
        self.assertRedirects(response, reverse("reservations:confirmation", args=[booking.pk]))
        self.assertEqual(booking.amount, Decimal("50.00"))
        self.assertEqual(booking.status, Reservation.Status.PENDING)
        self.assertEqual(booking.seat, seat)
        self.assertFalse(SeatHold.objects.filter(customer=self.first_customer).exists())

    def test_rate_catalog_contains_supplied_prices(self):
        expected = {
            "regular_1_hour": "50.00", "regular_3_hour": "140.00", "regular_5_hour": "200.00",
            "student_3_hour": "100.00", "barkada_3_hour": "490.00", "all_day_flexible": "350.00",
            "all_day_guaranteed": "450.00", "weekly_unlimited": "999.00", "monthly_unlimited": "2499.00",
            "unlimited_2_months": "4699.00", "unlimited_3_months": "6699.00", "unlimited_4_months": "8499.00",
            "unlimited_5_months": "9999.00", "literati_annual": "500.00",
        }
        for code, amount in expected.items():
            self.assertEqual(str(RATE_BY_CODE[code]["amount"]), amount)

    def test_literati_discount_applies_only_to_eligible_rates(self):
        Profile.objects.filter(user=self.first_customer).update(literati_expires_on=timezone.localdate() + timedelta(days=1))
        eligible = Reservation(customer=self.first_customer, visit_date=next_open_date(), pass_type=Reservation.PassType.REGULAR_3_HOUR)
        special = Reservation(customer=self.first_customer, visit_date=next_open_date(), pass_type=Reservation.PassType.STUDENT_3_HOUR)
        self.assertEqual(eligible.quote_for(self.first_customer), {
            "subtotal": Decimal("140.00"), "discount": Decimal("14.00"), "total": Decimal("126.00")
        })
        self.assertEqual(special.quote_for(self.first_customer)["discount"], Decimal("0.00"))

    def test_confirmation_ticket_and_calendar_are_customer_owned(self):
        self.client.force_login(self.second_customer)
        confirmation = self.client.get(reverse("reservations:confirmation", args=[self.reservation.pk]))
        self.assertContains(confirmation, self.reservation.reference)
        self.assertContains(confirmation, "Pending staff confirmation")
        calendar = self.client.get(reverse("reservations:calendar", args=[self.reservation.pk]))
        self.assertEqual(calendar["Content-Type"], "text/calendar; charset=utf-8")
        self.assertContains(calendar, "BEGIN:VCALENDAR")
        self.client.force_login(self.first_customer)
        self.assertEqual(self.client.get(reverse("reservations:confirmation", args=[self.reservation.pk])).status_code, 404)


class SeatAssignmentTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        self.second_customer = User.objects.create_user(email="second@example.com", password="FocusSeat!2026#")
        self.manager = User.objects.create_user(
            email="manager@example.com", password="FocusSeat!2026#", role=User.Role.FLOOR_MANAGER
        )
        self.staff = User.objects.create_user(email="staff@example.com", password="FocusSeat!2026#", role=User.Role.STAFF)
        self.seat = Seat.objects.create(code="T1", zone=Seat.Zone.FOCUS, capacity=2)
        self.date = next_open_date(4)
        self.booking = Reservation.objects.create(
            customer=self.customer,
            visit_date=self.date,
            pass_type=Reservation.PassType.REGULAR_3_HOUR,
            start_time=time(9, 0),
            end_time=time(12, 0),
        )

    def test_staff_cannot_access_floor_assignment(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("operations:floor"))
        self.assertEqual(response.status_code, 403)

    def test_floor_manager_can_assign_seat_and_confirm_request(self):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("operations:assign_seat", args=[self.booking.pk]), {"seat": self.seat.pk})
        self.assertRedirects(response, reverse("operations:floor"))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.seat, self.seat)
        self.assertEqual(self.booking.status, Reservation.Status.CONFIRMED)
        self.assertEqual(self.booking.assigned_by, self.manager)

    def test_floor_manager_cannot_assign_overlapping_reservation(self):
        Reservation.objects.create(
            customer=self.second_customer,
            visit_date=self.date,
            pass_type=Reservation.PassType.REGULAR_3_HOUR,
            start_time=time(10, 0),
            end_time=time(13, 0),
            party_size=1,
            seat=self.seat,
            status=Reservation.Status.CONFIRMED,
        )
        self.client.force_login(self.manager)
        self.client.post(reverse("operations:assign_seat", args=[self.booking.pk]), {"seat": self.seat.pk})
        self.booking.refresh_from_db()
        self.assertIsNone(self.booking.seat)

    def test_floor_manager_can_assign_same_seat_for_non_overlapping_times(self):
        Reservation.objects.create(
            customer=self.second_customer,
            visit_date=self.date,
            pass_type=Reservation.PassType.REGULAR_1_HOUR,
            start_time=time(8, 0),
            end_time=time(9, 0),
            seat=self.seat,
            status=Reservation.Status.CONFIRMED,
        )
        self.client.force_login(self.manager)
        response = self.client.post(reverse("operations:assign_seat", args=[self.booking.pk]), {"seat": self.seat.pk})
        self.assertRedirects(response, reverse("operations:floor"))
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.seat, self.seat)

    def test_floor_manager_cannot_assign_a_cancelled_reservation(self):
        self.booking.status = Reservation.Status.CANCELLED
        self.booking.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.manager)
        self.client.post(reverse("operations:assign_seat", args=[self.booking.pk]), {"seat": self.seat.pk})
        self.booking.refresh_from_db()
        self.assertIsNone(self.booking.seat)


class BookingRuleTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(email="guest@example.com", password="FocusSeat!2026#")
        self.other = User.objects.create_user(email="other-guest@example.com", password="FocusSeat!2026#")
        self.staff = User.objects.create_user(
            email="desk@example.com", password="FocusSeat!2026#", role=User.Role.STAFF
        )
        self.seat = Seat.objects.create(code="Z9", zone=Seat.Zone.FOCUS, capacity=1)
        self.visit_date = next_open_date(5)

    def test_sunday_availability_is_closed(self):
        sunday = timezone.localdate() + timedelta(days=(6 - timezone.localdate().weekday()) % 7 or 7)
        self.client.force_login(self.customer)
        response = self.client.get(reverse("reservations:availability"), {
            "pass_type": Reservation.PassType.REGULAR_1_HOUR,
            "date": sunday.isoformat(),
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("Sunday", response.json()["error"])

    def test_expired_hold_cannot_create_a_reservation(self):
        SeatHold.objects.create(
            customer=self.customer,
            seat=self.seat,
            visit_date=self.visit_date,
            start_time=time(9, 0),
            end_time=time(10, 0),
            pass_type=Reservation.PassType.REGULAR_1_HOUR,
            token=uuid.uuid4(),
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        self.client.force_login(self.customer)
        response = self.client.post(reverse("reservations:create"), {
            "visit_date": self.visit_date.isoformat(),
            "pass_type": Reservation.PassType.REGULAR_1_HOUR,
            "start_time": "09:00",
            "party_size": 1,
            "seat": self.seat.pk,
            "hold_token": str(self.customer.reservation_seat_hold.token),
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "hold")
        self.assertFalse(Reservation.objects.filter(customer=self.customer).exists())

    def test_customer_can_edit_notes_without_a_new_hold(self):
        booking = Reservation.objects.create(
            customer=self.customer,
            visit_date=self.visit_date,
            pass_type=Reservation.PassType.REGULAR_1_HOUR,
            start_time=time(9, 0),
            end_time=time(10, 0),
            seat=self.seat,
            amount=Decimal("50.00"),
        )
        self.client.force_login(self.customer)
        response = self.client.post(reverse("reservations:update", args=[booking.pk]), {
            "visit_date": self.visit_date.isoformat(),
            "pass_type": Reservation.PassType.REGULAR_1_HOUR,
            "start_time": "09:00",
            "party_size": 1,
            "seat": self.seat.pk,
            "customer_notes": "Need a quieter corner.",
        })
        self.assertRedirects(response, reverse("reservations:confirmation", args=[booking.pk]))
        booking.refresh_from_db()
        self.assertEqual(booking.customer_notes, "Need a quieter corner.")
        self.assertEqual(booking.seat, self.seat)

    def test_staff_status_change_keeps_the_saved_price(self):
        booking = Reservation.objects.create(
            customer=self.customer,
            visit_date=self.visit_date,
            pass_type=Reservation.PassType.REGULAR_3_HOUR,
            start_time=time(9, 0),
            end_time=time(12, 0),
            amount=Decimal("99.00"),
            discount_amount=Decimal("0.00"),
        )
        self.client.force_login(self.staff)
        response = self.client.post(reverse("operations:reservation_edit", args=[booking.pk]), {
            "customer": self.customer.pk,
            "visit_date": self.visit_date.isoformat(),
            "pass_type": Reservation.PassType.REGULAR_3_HOUR,
            "start_time": "09:00",
            "end_time": "12:00",
            "party_size": 1,
            "seating_preference": Reservation.SeatingPreference.ANY,
            "status": Reservation.Status.CONFIRMED,
            "payment_status": Reservation.PaymentStatus.UNPAID,
            "customer_notes": "",
            "staff_notes": "Confirmed at the desk.",
        })
        self.assertRedirects(response, reverse("operations:reservations"))
        booking.refresh_from_db()
        self.assertEqual(booking.amount, Decimal("99.00"))
        self.assertEqual(booking.status, Reservation.Status.CONFIRMED)

    def test_missing_visit_times_block_the_seat_for_the_day(self):
        Reservation.objects.create(
            customer=self.customer,
            visit_date=self.visit_date,
            pass_type=Reservation.PassType.HALF_DAY,
            seat=self.seat,
            status=Reservation.Status.CONFIRMED,
            amount=Decimal("220.00"),
        )
        overlap = Reservation(
            customer=self.other,
            visit_date=self.visit_date,
            pass_type=Reservation.PassType.REGULAR_1_HOUR,
            start_time=time(9, 0),
            end_time=time(10, 0),
            seat=self.seat,
            party_size=1,
        )
        with self.assertRaises(ValidationError):
            overlap.full_clean()

    def test_confirmation_modal_can_be_dismissed(self):
        booking = Reservation.objects.create(
            customer=self.customer,
            visit_date=self.visit_date,
            pass_type=Reservation.PassType.REGULAR_1_HOUR,
            start_time=time(9, 0),
            end_time=time(10, 0),
            amount=Decimal("50.00"),
        )
        self.client.force_login(self.customer)
        response = self.client.get(reverse("reservations:confirmation", args=[booking.pk]))
        self.assertContains(response, "data-confirmation-close")
        self.assertContains(response, booking.reference)

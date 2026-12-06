from datetime import timedelta

from django import forms
from django.db.models import Q
from django.core.exceptions import ValidationError
from django.utils import timezone

from accounts.models import User
from reservations.availability import end_time_for_rate, seat_statuses, start_times_for_rate
from reservations.models import Reservation, Seat, SeatHold
from reservations.rates import BOOKING_RATE_CHOICES, RATE_BY_CODE

FUTURE_RESERVATION_LIMIT = 4


def _open_dates_from(today=None, count=30):
    today = today or timezone.localdate()
    dates = []
    candidate = today
    while len(dates) < count:
        if candidate.weekday() < 6:
            dates.append(candidate)
        candidate += timedelta(days=1)
    return dates


class ReservationForm(forms.ModelForm):
    pass_type = forms.ChoiceField(choices=BOOKING_RATE_CHOICES, widget=forms.RadioSelect)
    visit_date = forms.DateField(
        label="Visit date",
        widget=forms.DateInput(attrs={"type": "date", "autocomplete": "off"}),
    )
    start_time = forms.TimeField(
        label="Start time",
        required=False,
        input_formats=["%H:%M", "%H:%M:%S"],
        widget=forms.TimeInput(attrs={"type": "time", "step": "1800"}),
    )
    end_time = forms.TimeField(required=False, widget=forms.HiddenInput())
    party_size = forms.IntegerField(
        min_value=1,
        max_value=5,
        initial=1,
        label="Guests",
        widget=forms.NumberInput(attrs={"min": 1, "max": 5, "inputmode": "numeric"}),
    )
    seat = forms.ModelChoiceField(queryset=Seat.objects.none(), required=False)
    hold_token = forms.CharField(required=False, widget=forms.HiddenInput())
    customer_notes = forms.CharField(
        required=False,
        label="Notes (optional)",
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": 1000}),
    )

    class Meta:
        model = Reservation
        fields = ("pass_type", "visit_date", "start_time", "end_time", "party_size", "seat", "customer_notes", "hold_token")

    def __init__(self, *args, customer=None, hold_owner=None, **kwargs):
        self.customer = customer
        self.hold_owner = hold_owner or customer
        super().__init__(*args, **kwargs)
        self.original_booking = {
            "customer_id": self.instance.customer_id,
            "visit_date": self.instance.visit_date,
            "start_time": self.instance.start_time,
            "end_time": self.instance.end_time,
            "pass_type": self.instance.pass_type,
            "party_size": self.instance.party_size,
            "seat_id": self.instance.seat_id,
        } if self.instance.pk else None
        self.fields["seat"].queryset = Seat.objects.filter(is_active=True).order_by("zone", "code")
        self.fields["seat"].widget.attrs["data-seat-fallback"] = "true"
        self.fields["pass_type"].widget.attrs.update({"data-rate-input": "true"})
        self.fields["visit_date"].widget = forms.DateInput(attrs={"type": "date", "autocomplete": "off"})
        self.fields["visit_date"].required = False
        self.fields["start_time"].required = False
        initial = self.initial.get("visit_date") or (self.instance.visit_date if self.instance.pk else None)
        if not initial:
            self.initial["visit_date"] = _open_dates_from()[0]
        if not self.instance.pk and not self.is_bound:
            self.initial.setdefault("pass_type", self.data.get("pass_type") or "regular_3_hour")
        if self.instance.pk:
            self.initial.setdefault("start_time", self.instance.start_time)
            self.initial.setdefault("end_time", self.instance.end_time)
            self.initial.setdefault("seat", self.instance.seat_id)

    def clean(self):
        cleaned = super().clean()
        pass_type = cleaned.get("pass_type")
        visit_date = cleaned.get("visit_date")
        start_time = cleaned.get("start_time")
        seat = cleaned.get("seat")
        party_size = cleaned.get("party_size")
        rate = RATE_BY_CODE.get(pass_type)
        if not rate or not visit_date or not party_size:
            return cleaned

        if visit_date < timezone.localdate():
            self.add_error("visit_date", "Choose today or a future date.")
        if self.customer:
            active_count = self.customer.reservations.filter(
                visit_date__gte=timezone.localdate(),
                status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
            ).exclude(pk=self.instance.pk).count()
            if active_count >= FUTURE_RESERVATION_LIMIT:
                self.add_error(
                    "visit_date",
                    "You already have four future reservations. Cancel or complete one before booking another.",
                )
        if visit_date.weekday() == 6:
            self.add_error("visit_date", "Kopizina is closed on Sundays. Choose Monday–Saturday.")
        if pass_type == Reservation.PassType.BARKADA_3_HOUR:
            if party_size > 5:
                self.add_error("party_size", "The Barkada Bundle includes up to five guests.")
            if seat and seat.zone != Seat.Zone.GROUP:
                self.add_error("seat", "Choose a group table for the Barkada Bundle.")
        elif party_size != 1:
            self.add_error("party_size", "This rate is for one guest. Choose the Barkada Bundle for a group.")

        if not start_time:
            self.add_error("start_time", "Choose an available time slot.")
            return cleaned
        possible_times = start_times_for_rate(pass_type, visit_date)
        if start_time not in possible_times:
            self.add_error("start_time", "Choose one of the available start times for this rate.")
        end_time = end_time_for_rate(pass_type, start_time)
        if end_time:
            cleaned["end_time"] = end_time
        elif cleaned.get("end_time"):
            end_time = cleaned["end_time"]
        if not end_time:
            self.add_error("start_time", "Choose a valid time for this rate.")
            return cleaned

        if rate.get("seat_required") and not seat:
            self.add_error("seat", "Choose an available seat on the floor plan.")
        if seat:
            states = seat_statuses(
                pass_type,
                visit_date,
                start_time,
                party_size=party_size,
                customer=self.customer,
                exclude_reservation_id=self.instance.pk,
                hold_owner=self.hold_owner,
            )
            state = next((row["state"] for row in states if row["seat"].pk == seat.pk), "unavailable")
            if state not in {"open", "yours"}:
                self.add_error("seat", "That seat is no longer available. Choose another open seat.")
            hold = SeatHold.objects.filter(
                customer=self.customer, held_by=self.hold_owner
            ).first() if self.customer and self.hold_owner else None
            token = cleaned.get("hold_token")
            if not hold or not hold.is_active or str(hold.token) != token or hold.seat_id != seat.pk:
                unchanged_existing_booking = bool(
                    self.original_booking
                    and self.original_booking["customer_id"] == getattr(self.customer, "pk", None)
                    and self.original_booking["seat_id"] == seat.pk
                    and self.original_booking["visit_date"] == visit_date
                    and self.original_booking["start_time"] == start_time
                    and self.original_booking["end_time"] == end_time
                    and self.original_booking["pass_type"] == pass_type
                    and self.original_booking["party_size"] == party_size
                )
                if not unchanged_existing_booking:
                    self.add_error("seat", "Select an open seat and hold it before continuing.")
        elif cleaned.get("hold_token"):
            cleaned["hold_token"] = ""

        if not self.errors:
            self.instance.seating_preference = {
                Seat.Zone.WINDOW: Reservation.SeatingPreference.WINDOW,
                Seat.Zone.FOCUS: Reservation.SeatingPreference.FOCUS,
                Seat.Zone.GROUP: Reservation.SeatingPreference.SHARED,
            }.get(seat.zone if seat else None, Reservation.SeatingPreference.ANY)
            self.instance.visit_date = visit_date
            self.instance.start_time = start_time
            self.instance.end_time = end_time
            self.instance.pass_type = pass_type
            self.instance.party_size = party_size
            self.instance.seat = seat
            self.instance.customer = self.customer or self.instance.customer
            try:
                self.instance.clean()
            except ValidationError as exc:
                for field, errors in exc.error_dict.items():
                    for error in errors:
                        self.add_error(field if field in self.fields else None, error)
        return cleaned

    def save(self, commit=True):
        reservation = super().save(commit=False)
        reservation.customer = self.customer or reservation.customer
        reservation.start_time = self.cleaned_data["start_time"]
        reservation.end_time = self.cleaned_data["end_time"]
        reservation.seating_preference = {
            Seat.Zone.WINDOW: Reservation.SeatingPreference.WINDOW,
            Seat.Zone.FOCUS: Reservation.SeatingPreference.FOCUS,
            Seat.Zone.GROUP: Reservation.SeatingPreference.SHARED,
        }.get(reservation.seat.zone if reservation.seat else None, Reservation.SeatingPreference.ANY)
        quote = reservation.quote_for(reservation.customer)
        reservation.amount = quote["total"]
        reservation.discount_amount = quote["discount"]
        if self.instance.pk:
            reservation.status = Reservation.Status.PENDING
            reservation.assigned_by = None
        if commit:
            reservation.save()
            self.save_m2m()
        return reservation


class StaffBookingForm(ReservationForm):
    status = forms.ChoiceField(choices=Reservation.Status.choices)
    payment_status = forms.ChoiceField(choices=Reservation.PaymentStatus.choices)
    staff_notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3, "maxlength": 1000}))

    class Meta(ReservationForm.Meta):
        fields = (
            "customer", "pass_type", "visit_date", "start_time", "end_time", "party_size",
            "seat", "customer_notes", "hold_token", "status", "payment_status", "staff_notes",
        )

    def __init__(self, *args, customer=None, hold_owner=None, **kwargs):
        super().__init__(*args, customer=customer, hold_owner=hold_owner, **kwargs)
        self.fields["customer"].queryset = User.objects.filter(
            role=User.Role.CUSTOMER, is_active=True
        ).order_by("last_name", "first_name", "email")
        if customer and not self.is_bound:
            self.initial["customer"] = customer.pk
        self.fields["status"].initial = self.instance.status or Reservation.Status.PENDING
        self.fields["payment_status"].initial = self.instance.payment_status or Reservation.PaymentStatus.UNPAID

    def clean(self):
        if self.cleaned_data.get("status"):
            self.instance.status = self.cleaned_data["status"]
        return super().clean()

    def save(self, commit=True):
        original_amount = self.instance.amount
        original_discount = self.instance.discount_amount
        original = self.original_booking
        customer = self.cleaned_data["customer"]
        reprice = bool(
            not original
            or original["customer_id"] != customer.pk
            or original["pass_type"] != self.cleaned_data["pass_type"]
        )
        reservation = super().save(commit=False)
        if not reprice:
            reservation.amount = original_amount
            reservation.discount_amount = original_discount
        reservation.status = self.cleaned_data["status"]
        reservation.payment_status = self.cleaned_data["payment_status"]
        if commit:
            reservation.save()
            self.save_m2m()
        return reservation


class StaffReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = (
            "customer", "visit_date", "pass_type", "start_time", "end_time", "party_size", "seat",
            "seating_preference", "status", "payment_status", "customer_notes", "staff_notes",
        )
        widgets = {
            "visit_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": "1800"}),
            "end_time": forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": "1800"}),
        }

    def __init__(self, *args, allow_seat=True, **kwargs):
        self.allow_seat = allow_seat
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = User.objects.filter(role=User.Role.CUSTOMER, is_active=True)
        self.fields["pass_type"].choices = BOOKING_RATE_CHOICES + (("half_day", "Legacy half-day reservation"),)
        self.fields["seat"].queryset = Seat.objects.filter(is_active=True)
        if not allow_seat:
            self.fields.pop("seat")

    def clean(self):
        cleaned = super().clean()
        customer = cleaned.get("customer")
        visit_date = cleaned.get("visit_date")
        if customer and visit_date and visit_date >= timezone.localdate():
            active_count = customer.reservations.filter(
                visit_date__gte=timezone.localdate(),
                status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED),
            ).exclude(pk=self.instance.pk).count()
            if active_count >= FUTURE_RESERVATION_LIMIT:
                self.add_error(
                    "visit_date",
                    "You already have four future reservations. Cancel or complete one before booking another.",
                )
        if not all(cleaned.get(key) for key in ("customer", "visit_date", "pass_type", "start_time", "end_time", "party_size")):
            return cleaned
        candidate = self.instance
        for field in ("customer", "visit_date", "pass_type", "start_time", "end_time", "party_size", "seat", "status"):
            if field in cleaned:
                setattr(candidate, field, cleaned[field])
        try:
            candidate.full_clean()
        except ValidationError as exc:
            if hasattr(exc, "error_dict"):
                for field, errors in exc.error_dict.items():
                    for error in errors:
                        self.add_error(field if field in self.fields else None, error)
            else:
                self.add_error(None, exc)
        return cleaned

    def save(self, commit=True):
        reservation = super().save(commit=False)
        pricing_inputs = {"pass_type", "customer"}
        if reservation._state.adding or pricing_inputs.intersection(self.changed_data):
            quote = reservation.quote_for(reservation.customer)
            reservation.amount = quote["total"]
            reservation.discount_amount = quote["discount"]
        if commit:
            reservation.save()
            self.save_m2m()
        return reservation


class SeatAssignmentForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ("seat",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        reservation = self.instance
        candidates = Seat.objects.filter(is_active=True, capacity__gte=reservation.party_size)
        rate = RATE_BY_CODE.get(reservation.pass_type, {})
        if rate.get("seat_zone"):
            candidates = candidates.filter(zone=rate["seat_zone"])
        self.fields["seat"].queryset = candidates.order_by("zone", "code")
        if reservation.seat_id:
            self.fields["seat"].initial = reservation.seat_id

    def clean_seat(self):
        seat = self.cleaned_data.get("seat")
        if not seat:
            raise forms.ValidationError("Choose a seat.")
        reservation = self.instance
        if seat.capacity < reservation.party_size:
            raise forms.ValidationError("This seat cannot fit the full party.")
        rate = RATE_BY_CODE.get(reservation.pass_type, {})
        if rate.get("seat_zone") and seat.zone != rate["seat_zone"]:
            raise forms.ValidationError("Choose a group table for the Barkada Bundle.")
        conflicts = Reservation.objects.filter(
            seat=seat,
            visit_date=reservation.visit_date,
            status__in=(Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN),
        ).exclude(pk=reservation.pk)
        if reservation.start_time and reservation.end_time:
            conflicts = conflicts.filter(
                Q(start_time__isnull=True)
                | Q(end_time__isnull=True)
                | Q(start_time__lt=reservation.end_time, end_time__gt=reservation.start_time)
            )
        if conflicts.exists():
            raise forms.ValidationError("This seat is taken during the selected time.")
        return seat


class ReservationCancellationForm(forms.ModelForm):
    cancellation_reason = forms.CharField(
        label="Why are you cancelling?",
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 4, "maxlength": 500}),
        help_text="Your reason will be shared with the floor team.",
    )

    class Meta:
        model = Reservation
        fields = ("cancellation_reason",)

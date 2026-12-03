from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from reservations.models import Reservation, Seat

User = get_user_model()


class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ("visit_date", "pass_type", "party_size", "seating_preference", "customer_notes")
        widgets = {
            "visit_date": forms.DateInput(attrs={"type": "date"}),
            "party_size": forms.NumberInput(attrs={"min": 1, "max": 8}),
            "customer_notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["visit_date"].widget.attrs["min"] = timezone.localdate().isoformat()

    def clean_visit_date(self):
        visit_date = self.cleaned_data["visit_date"]
        if visit_date < timezone.localdate():
            raise forms.ValidationError("Choose today or a future date.")
        return visit_date

    def save(self, commit=True):
        reservation = super().save(commit=False)
        reservation.amount = reservation.expected_amount
        if commit:
            reservation.save()
            self.save_m2m()
        return reservation


class StaffReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = (
            "customer",
            "visit_date",
            "pass_type",
            "party_size",
            "seating_preference",
            "seat",
            "status",
            "payment_status",
            "customer_notes",
            "staff_notes",
        )
        widgets = {
            "visit_date": forms.DateInput(attrs={"type": "date"}),
            "party_size": forms.NumberInput(attrs={"min": 1, "max": 8}),
            "customer_notes": forms.Textarea(attrs={"rows": 2}),
            "staff_notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, allow_seat=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = User.objects.filter(role=User.Role.CUSTOMER, is_active=True)
        if allow_seat:
            self.fields["seat"].queryset = Seat.objects.filter(is_active=True)
        else:
            self.fields.pop("seat")

    def clean_visit_date(self):
        visit_date = self.cleaned_data["visit_date"]
        if visit_date < timezone.localdate() and (
            not self.instance.pk or visit_date != self.instance.visit_date
        ):
            raise forms.ValidationError("Choose today or a future date for a new reservation.")
        return visit_date

    def clean(self):
        cleaned = super().clean()
        seat = cleaned.get("seat")
        party_size = cleaned.get("party_size")
        if seat and party_size and seat.capacity < party_size:
            self.add_error("seat", "This seat cannot fit the full party.")
        return cleaned

    def save(self, commit=True):
        reservation = super().save(commit=False)
        reservation.amount = reservation.expected_amount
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
        available = Seat.objects.filter(is_active=True)
        if self.instance.pk:
            blocked_seats = Reservation.objects.filter(
                visit_date=self.instance.visit_date,
                status__in=[Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN],
            ).exclude(pk=self.instance.pk).values_list("seat_id", flat=True)
            available = available.exclude(pk__in=blocked_seats)
        self.fields["seat"].queryset = available.order_by("zone", "code")

    def clean_seat(self):
        seat = self.cleaned_data["seat"]
        if seat.capacity < self.instance.party_size:
            raise forms.ValidationError("This seat cannot fit the full party.")
        conflict = Reservation.objects.filter(
            seat=seat,
            visit_date=self.instance.visit_date,
            status__in=[Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN],
        ).exclude(pk=self.instance.pk)
        if conflict.exists():
            raise forms.ValidationError("This seat is already assigned for that date.")
        return seat

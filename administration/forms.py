from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile, User
from operations.models import AttendanceRecord, StaffProfile
from reservations.models import Reservation, Seat


class AdminCustomerForm(forms.ModelForm):
    phone = forms.CharField(max_length=32, required=False)
    address = forms.CharField(max_length=240, required=False)
    literati_expires_on = forms.DateField(
        label="Literati membership valid through",
        widget=forms.DateInput(attrs={"type": "date"}),
        required=False,
        help_text="Set this after verifying the annual membership payment. The 10% rate discount ends after this date.",
    )
    password = forms.CharField(
        label="Temporary password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
        help_text="Set a password when creating an account. Leave blank when editing to keep the current password.",
    )
    password_confirmation = forms.CharField(
        label="Confirm temporary password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
    )

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "is_active")
        widgets = {"email": forms.EmailInput(attrs={"autocomplete": "email"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].required = self.instance.pk is None
        self.fields["password_confirmation"].required = self.instance.pk is None
        if self.instance.pk:
            profile = Profile.objects.filter(user=self.instance).first()
            if profile:
                self.fields["phone"].initial = profile.phone
                self.fields["address"].initial = profile.address
                self.fields["literati_expires_on"].initial = profile.literati_expires_on

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if password:
            candidate = User(
                email=self.cleaned_data.get("email", self.instance.email),
                first_name=self.cleaned_data.get("first_name", self.instance.first_name),
                last_name=self.cleaned_data.get("last_name", self.instance.last_name),
            )
            try:
                validate_password(password, user=candidate)
            except DjangoValidationError as error:
                raise forms.ValidationError(error.messages) from error
        return password

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        matches = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            matches = matches.exclude(pk=self.instance.pk)
        if matches.exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirmation = cleaned.get("password_confirmation")
        if password and confirmation != password:
            self.add_error("password_confirmation", "The passwords do not match.")
        if self.instance.pk and self.instance.is_active and not cleaned.get("is_active", True):
            active_statuses = [Reservation.Status.PENDING, Reservation.Status.CONFIRMED, Reservation.Status.CHECKED_IN]
            upcoming = self.instance.reservations.filter(
                visit_date__gte=timezone.localdate(),
                status__in=active_statuses,
            ).exists()
            if upcoming:
                self.add_error("is_active", "Cancel or complete upcoming reservations before deactivating this account.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = User.Role.CUSTOMER
        user.is_staff = False
        user.is_superuser = False
        password = self.cleaned_data.get("password")
        if password:
            user.set_password(password)
        if commit:
            with transaction.atomic():
                user.save()
                Profile.objects.update_or_create(
                    user=user,
                    defaults={
                        "phone": self.cleaned_data["phone"],
                        "address": self.cleaned_data["address"],
                        "literati_expires_on": self.cleaned_data["literati_expires_on"],
                    },
                )
        return user


class AdminEmployeeForm(forms.ModelForm):
    role = forms.ChoiceField(choices=(
        (User.Role.STAFF, "Staff"),
        (User.Role.FLOOR_MANAGER, "Floor manager"),
    ))
    job_title = forms.CharField(max_length=80)
    hired_on = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    contact_number = forms.CharField(max_length=32, required=False)
    password = forms.CharField(
        label="Temporary password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
        help_text="Set a password when creating an account. Leave blank when editing to keep the current password.",
    )
    password_confirmation = forms.CharField(
        label="Confirm temporary password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
    )

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "is_active")
        widgets = {"email": forms.EmailInput(attrs={"autocomplete": "email"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].required = self.instance.pk is None
        self.fields["password_confirmation"].required = self.instance.pk is None
        if self.instance.pk:
            profile = StaffProfile.objects.filter(user=self.instance).first()
            if profile:
                self.fields["role"].initial = self.instance.role
                self.fields["job_title"].initial = profile.job_title
                self.fields["hired_on"].initial = profile.hired_on
                self.fields["contact_number"].initial = profile.contact_number
        else:
            self.fields["role"].initial = User.Role.STAFF
            self.fields["job_title"].initial = "Team member"
            self.fields["hired_on"].initial = timezone.localdate()

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if password:
            candidate = User(
                email=self.cleaned_data.get("email", self.instance.email),
                first_name=self.cleaned_data.get("first_name", self.instance.first_name),
                last_name=self.cleaned_data.get("last_name", self.instance.last_name),
            )
            try:
                validate_password(password, user=candidate)
            except DjangoValidationError as error:
                raise forms.ValidationError(error.messages) from error
        return password

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        matches = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            matches = matches.exclude(pk=self.instance.pk)
        if matches.exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirmation = cleaned.get("password_confirmation")
        if password and confirmation != password:
            self.add_error("password_confirmation", "The passwords do not match.")
        if self.instance.pk and self.instance.is_active and not cleaned.get("is_active", True):
            open_shift = AttendanceRecord.objects.filter(
                staff_member=self.instance,
                work_date=timezone.localdate(),
                clock_out__isnull=True,
            ).exists()
            if open_shift:
                self.add_error("is_active", "Clock out this employee before deactivating the account.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = self.cleaned_data["role"]
        user.is_staff = False
        user.is_superuser = False
        password = self.cleaned_data.get("password")
        if password:
            user.set_password(password)
        if commit:
            with transaction.atomic():
                user.save()
                StaffProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        "job_title": self.cleaned_data["job_title"],
                        "hired_on": self.cleaned_data["hired_on"],
                        "contact_number": self.cleaned_data["contact_number"],
                    },
                )
        return user


class AdminSeatForm(forms.ModelForm):
    class Meta:
        model = Seat
        fields = ("code", "zone", "description", "capacity", "is_active", "maintenance_note")
        widgets = {"capacity": forms.NumberInput(attrs={"min": 1, "max": 99})}

    def clean_capacity(self):
        capacity = self.cleaned_data["capacity"]
        if capacity < 1:
            raise forms.ValidationError("Seat capacity must be at least one.")
        return capacity

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from accounts.models import Profile, User


class CustomerSignupForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = User.Role.CUSTOMER
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
            self.save_m2m()
        return user


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class ProfileForm(forms.ModelForm):
    phone = forms.CharField(max_length=32, required=False)
    address = forms.CharField(max_length=240, required=False)

    class Meta:
        model = User
        fields = ("first_name", "last_name")

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, instance=user, **kwargs)
        if user:
            profile, _ = Profile.objects.get_or_create(user=user)
            self.fields["phone"].initial = profile.phone
            self.fields["address"].initial = profile.address

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit and self.user:
            Profile.objects.update_or_create(
                user=self.user,
                defaults={"phone": self.cleaned_data["phone"], "address": self.cleaned_data["address"]},
            )
        return user

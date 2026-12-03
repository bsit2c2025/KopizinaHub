from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.contrib.auth import logout

from accounts.access import customer_required
from accounts.forms import CustomerSignupForm, EmailAuthenticationForm, ProfileForm
from accounts.models import Profile
from reservations.models import LoyaltyAccount, PassWallet


def signup(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect("administration:dashboard")
        if request.user.is_staff_member:
            return redirect("operations:dashboard")
        return redirect("profile")
    form = CustomerSignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your customer account is ready.")
        return redirect("profile")
    return render(request, "accounts/signup.html", {"form": form})


class CustomerLoginView(LoginView):
    authentication_form = EmailAuthenticationForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Welcome back.")
        return response

    def get_success_url(self):
        if self.request.user.is_superuser:
            return reverse("administration:dashboard")
        if self.request.user.is_staff_member:
            return reverse("operations:dashboard")
        return reverse("profile")


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have signed out.")
    return redirect("core:home")


@customer_required
def profile(request):
    user_profile, _ = Profile.objects.get_or_create(user=request.user)
    pass_wallet, _ = PassWallet.objects.get_or_create(customer=request.user)
    loyalty_account, _ = LoyaltyAccount.objects.get_or_create(customer=request.user)
    reservations = request.user.reservations.select_related("seat").order_by("-visit_date", "-created_at")
    return render(
        request,
        "accounts/profile.html",
        {
            "profile": user_profile,
            "pass_wallet": pass_wallet,
            "pass_transactions": pass_wallet.transactions.select_related("recorded_by")[:8],
            "loyalty_account": loyalty_account,
            "loyalty_transactions": loyalty_account.transactions.select_related("recorded_by")[:8],
            "reservations": reservations[:8],
            "reservation_count": request.user.reservations.count(),
        },
    )


@customer_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile was updated.")
        return redirect("profile")
    return render(request, "accounts/profile_form.html", {"form": form})


class CustomerPasswordChangeView(SuccessMessageMixin, PasswordChangeView):
    form_class = PasswordChangeForm
    template_name = "accounts/password_change_form.html"
    success_url = reverse_lazy("profile")
    success_message = "Your password was changed."

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_customer and not request.user.is_superuser:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

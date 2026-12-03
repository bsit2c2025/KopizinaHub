from django.urls import path

from accounts.views import CustomerLoginView, CustomerPasswordChangeView, logout_view, signup

app_name = "accounts"

urlpatterns = [
    path("signup/", signup, name="signup"),
    path("login/", CustomerLoginView.as_view(), name="login"),
    path("logout/", logout_view, name="logout"),
    path("password/", CustomerPasswordChangeView.as_view(), name="password_change"),
]

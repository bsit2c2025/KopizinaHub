from django.shortcuts import render

# Create your views here.
from django.shortcuts import render

from reservations.models import Seat
from reservations.rates import RATE_GROUPS


def home(request):
    return render(
        request,
        "core/home.html",
        {
            "active_seat_count": Seat.objects.filter(is_active=True).count(),
            "rate_groups": RATE_GROUPS,
        },
    )


def terms(request):
    return render(request, "core/terms.html")


def privacy(request):
    return render(request, "core/privacy.html")


def not_found(request, exception):
    return render(request, "404.html", status=404)

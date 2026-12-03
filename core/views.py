from django.shortcuts import render

# Create your views here.
from django.shortcuts import render

from reservations.models import Seat


def home(request):
    return render(
        request,
        "core/home.html",
        {"active_seat_count": Seat.objects.filter(is_active=True).count()},
    )

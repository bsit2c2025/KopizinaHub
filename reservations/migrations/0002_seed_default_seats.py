from django.db import migrations


def add_default_seats(apps, schema_editor):
    Seat = apps.get_model("reservations", "Seat")
    seats = []
    seats.extend((f"W{number}", "window", 1) for number in range(1, 5))
    seats.extend((f"F{number}", "focus", 1) for number in range(1, 7))
    seats.extend((f"G{number}", "group", 8 if number < 3 else 4) for number in range(1, 5))
    Seat.objects.bulk_create(
        [Seat(code=code, zone=zone, capacity=capacity, is_active=True) for code, zone, capacity in seats],
        ignore_conflicts=True,
    )


def remove_default_seats(apps, schema_editor):
    Seat = apps.get_model("reservations", "Seat")
    codes = (
        [f"W{number}" for number in range(1, 5)]
        + [f"F{number}" for number in range(1, 7)]
        + [f"G{number}" for number in range(1, 5)]
    )
    Seat.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):
    dependencies = [("reservations", "0001_initial")]

    operations = [migrations.RunPython(add_default_seats, remove_default_seats)]

from django.db import migrations


FORWARD_SQL = """
CREATE TRIGGER reservation_no_overlap_insert
BEFORE INSERT ON reservations_reservation
FOR EACH ROW
WHEN NEW.seat_id IS NOT NULL
 AND NEW.status IN ('pending', 'confirmed', 'checked_in')
BEGIN
    SELECT RAISE(ABORT, 'seat is already reserved during that time')
    WHERE EXISTS (
        SELECT 1
        FROM reservations_reservation existing
        WHERE existing.seat_id = NEW.seat_id
          AND existing.visit_date = NEW.visit_date
          AND existing.status IN ('pending', 'confirmed', 'checked_in')
          AND (
              existing.start_time IS NULL
              OR existing.end_time IS NULL
              OR NEW.start_time IS NULL
              OR NEW.end_time IS NULL
              OR (existing.start_time < NEW.end_time AND existing.end_time > NEW.start_time)
          )
    );
END;

CREATE TRIGGER reservation_no_overlap_update
BEFORE UPDATE ON reservations_reservation
FOR EACH ROW
WHEN NEW.seat_id IS NOT NULL
 AND NEW.status IN ('pending', 'confirmed', 'checked_in')
BEGIN
    SELECT RAISE(ABORT, 'seat is already reserved during that time')
    WHERE EXISTS (
        SELECT 1
        FROM reservations_reservation existing
        WHERE existing.id != NEW.id
          AND existing.seat_id = NEW.seat_id
          AND existing.visit_date = NEW.visit_date
          AND existing.status IN ('pending', 'confirmed', 'checked_in')
          AND (
              existing.start_time IS NULL
              OR existing.end_time IS NULL
              OR NEW.start_time IS NULL
              OR NEW.end_time IS NULL
              OR (existing.start_time < NEW.end_time AND existing.end_time > NEW.start_time)
          )
    );
END;

CREATE TRIGGER reservation_future_quota_insert
BEFORE INSERT ON reservations_reservation
FOR EACH ROW
WHEN NEW.visit_date >= date('now', '+8 hours')
 AND NEW.status IN ('pending', 'confirmed')
BEGIN
    SELECT RAISE(ABORT, 'customer already has four future reservations')
    WHERE (
        SELECT COUNT(*)
        FROM reservations_reservation existing
        WHERE existing.customer_id = NEW.customer_id
          AND existing.visit_date >= date('now', '+8 hours')
          AND existing.status IN ('pending', 'confirmed')
    ) >= 4;
END;

CREATE TRIGGER reservation_future_quota_update
BEFORE UPDATE ON reservations_reservation
FOR EACH ROW
WHEN NEW.visit_date >= date('now', '+8 hours')
 AND NEW.status IN ('pending', 'confirmed')
BEGIN
    SELECT RAISE(ABORT, 'customer already has four future reservations')
    WHERE (
        SELECT COUNT(*)
        FROM reservations_reservation existing
        WHERE existing.id != NEW.id
          AND existing.customer_id = NEW.customer_id
          AND existing.visit_date >= date('now', '+8 hours')
          AND existing.status IN ('pending', 'confirmed')
    ) >= 4;
END;
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS reservation_future_quota_update;
DROP TRIGGER IF EXISTS reservation_future_quota_insert;
DROP TRIGGER IF EXISTS reservation_no_overlap_update;
DROP TRIGGER IF EXISTS reservation_no_overlap_insert;
"""


class Migration(migrations.Migration):

    dependencies = [
        ('reservations', '0006_seat_needs_cleaning_alter_reservation_status'),
    ]

    operations = [
        migrations.RunSQL(FORWARD_SQL, REVERSE_SQL),
    ]

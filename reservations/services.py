from django.core.exceptions import ValidationError
from django.db import transaction

from reservations.models import LoyaltyAccount, LoyaltyTransaction, PassTransaction, PassWallet


@transaction.atomic
def record_pass_change(customer, delta, kind, reason, recorded_by=None, reservation=None):
    wallet, _ = PassWallet.objects.get_or_create(customer=customer)
    wallet = PassWallet.objects.select_for_update().get(pk=wallet.pk)
    new_balance = wallet.visits_remaining + delta
    if delta == 0 or new_balance < 0:
        raise ValidationError("Pass balance changes must be nonzero and cannot make the balance negative.")
    wallet.visits_remaining = new_balance
    wallet.save(update_fields=["visits_remaining", "updated_at"])
    return PassTransaction.objects.create(
        wallet=wallet,
        delta=delta,
        kind=kind,
        reason=reason,
        recorded_by=recorded_by,
        reservation=reservation,
    )


@transaction.atomic
def record_loyalty_change(customer, delta, reason, recorded_by=None, reservation=None):
    account, _ = LoyaltyAccount.objects.get_or_create(customer=customer)
    account = LoyaltyAccount.objects.select_for_update().get(pk=account.pk)
    new_balance = account.points_balance + delta
    if delta == 0 or new_balance < 0:
        raise ValidationError("Loyalty changes must be nonzero and cannot make the balance negative.")
    account.points_balance = new_balance
    account.save(update_fields=["points_balance", "updated_at"])
    return LoyaltyTransaction.objects.create(
        account=account,
        delta=delta,
        reason=reason,
        recorded_by=recorded_by,
        reservation=reservation,
    )

from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import Profile, User
from operations.models import StaffProfile
from reservations.models import LoyaltyAccount, PassWallet


@receiver(post_save, sender=User)
def ensure_account_records(sender, instance, created, **kwargs):
    Profile.objects.get_or_create(user=instance)
    if instance.role == User.Role.CUSTOMER:
        PassWallet.objects.get_or_create(customer=instance)
        LoyaltyAccount.objects.get_or_create(customer=instance)
    elif instance.role in {User.Role.STAFF, User.Role.FLOOR_MANAGER}:
        StaffProfile.objects.get_or_create(
            user=instance,
            defaults={"job_title": instance.get_role_display()},
        )

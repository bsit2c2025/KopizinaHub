from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class RegistrationAndAccessTests(TestCase):
    def test_public_registration_ignores_submitted_role(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "first_name": "Taylor",
                "last_name": "Member",
                "email": "taylor@example.com",
                "password1": "FocusSeat!2026#",
                "password2": "FocusSeat!2026#",
                "role": User.Role.FLOOR_MANAGER,
                "is_staff": "true",
                "is_superuser": "true",
            },
        )
        self.assertRedirects(response, reverse("profile"))
        user = User.objects.get(email="taylor@example.com")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password("FocusSeat!2026#"))
        self.assertNotEqual(user.password, "FocusSeat!2026#")

    def test_guest_is_redirected_from_staff_workspace(self):
        response = self.client.get(reverse("operations:dashboard"))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('operations:dashboard')}")

    def test_customer_cannot_open_staff_workspace(self):
        customer = User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        self.client.force_login(customer)
        response = self.client.get(reverse("operations:dashboard"))
        self.assertEqual(response.status_code, 403)

    def test_deactivated_customer_session_cannot_open_customer_workspace(self):
        customer = User.objects.create_user(email="deactivated@example.com", password="FocusSeat!2026#")
        self.client.force_login(customer)
        customer.is_active = False
        customer.save(update_fields=["is_active"])
        response = self.client.get(reverse("reservations:list"))
        self.assertNotEqual(response.status_code, 200)

    def test_staff_cannot_open_custom_admin_dashboard(self):
        staff = User.objects.create_user(
            email="staff@example.com", password="FocusSeat!2026#", role=User.Role.STAFF
        )
        self.client.force_login(staff)
        response = self.client.get("/admin/")
        self.assertNotEqual(response.status_code, 200)

    def test_customer_cannot_open_custom_admin_dashboard(self):
        customer = User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        self.client.force_login(customer)
        response = self.client.get("/admin/")
        self.assertNotEqual(response.status_code, 200)

    def test_only_active_superuser_can_open_custom_admin_dashboard(self):
        admin = User.objects.create_superuser(email="root@example.com", password="FocusSeat!2026#")
        self.client.force_login(admin)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)

    def test_staff_login_sends_user_to_staff_workspace(self):
        staff = User.objects.create_user(email="worker@example.com", password="FocusSeat!2026#", role=User.Role.STAFF)
        response = self.client.post(
            reverse("accounts:login"), {"username": staff.email, "password": "FocusSeat!2026#"}
        )
        self.assertRedirects(response, reverse("operations:dashboard"))

    def test_login_normalizes_email_case(self):
        User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        response = self.client.post(
            reverse("accounts:login"), {"username": "MEMBER@Example.com", "password": "FocusSeat!2026#"}
        )
        self.assertRedirects(response, reverse("profile"))

    def test_successful_login_displays_welcome_toast(self):
        User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "member@example.com", "password": "FocusSeat!2026#"},
            follow=True,
        )
        self.assertContains(response, "Welcome back.")
        self.assertContains(response, 'class="toast toast--success"')
        self.assertContains(response, 'data-toast-timeout="7000"')

    def test_logout_displays_confirmation_toast(self):
        customer = User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        self.client.force_login(customer)
        response = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "You have signed out.")
        self.assertContains(response, 'class="toast toast--success"')

    def test_customer_can_edit_own_profile(self):
        customer = User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        self.client.force_login(customer)
        response = self.client.post(
            reverse("profile_edit"),
            {"first_name": "Member", "last_name": "One", "phone": "+639000000000", "address": "Lucena City"},
        )
        self.assertRedirects(response, reverse("profile"))
        customer.refresh_from_db()
        self.assertEqual(customer.first_name, "Member")
        self.assertEqual(customer.profile.phone, "+639000000000")

    def test_customer_can_change_password(self):
        customer = User.objects.create_user(email="member@example.com", password="FocusSeat!2026#")
        self.client.force_login(customer)
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": "FocusSeat!2026#",
                "new_password1": "QuietDesk!2027#",
                "new_password2": "QuietDesk!2027#",
            },
        )
        self.assertRedirects(response, reverse("profile"))
        customer.refresh_from_db()
        self.assertTrue(customer.check_password("QuietDesk!2027#"))

    def test_customer_profile_is_not_available_to_superuser(self):
        admin = User.objects.create_superuser(email="root@example.com", password="FocusSeat!2026#")
        self.client.force_login(admin)
        response = self.client.get(reverse("profile"))
        self.assertEqual(response.status_code, 403)

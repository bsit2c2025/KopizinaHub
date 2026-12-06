from django.test import TestCase, override_settings
from django.urls import reverse


class LandingPageFooterTests(TestCase):
    def test_contact_and_social_links_are_present_in_shared_footer(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "components.css?v=dark-hero-panels-20261206")
        self.assertContains(response, 'data-section-nav="passes" aria-current="page"')
        self.assertContains(response, 'href="#contact">Contact us</a>')
        self.assertContains(response, 'id="contact"')
        self.assertContains(response, 'src="/static/img/kopizina-logo.png"')
        self.assertContains(response, 'src="/static/img/kopizina-logo-dark.png"')
        self.assertContains(response, "3rd Floor Leonida Bldg.")
        self.assertContains(response, "0920 604 4810")
        self.assertContains(response, "mailto:kopizina.co@gmail.com")
        self.assertContains(response, "https://wa.me/639958746377")
        self.assertContains(response, "https://m.me/kopizina")
        self.assertContains(response, "https://www.facebook.com/kopizina")
        self.assertContains(response, "https://www.tiktok.com/@kopizina")


class PublicPolicyPageTests(TestCase):
    def test_terms_and_privacy_pages_render_and_are_linked_from_the_footer(self):
        terms_response = self.client.get(reverse("core:terms"))
        privacy_response = self.client.get(reverse("core:privacy"))

        self.assertEqual(terms_response.status_code, 200)
        self.assertEqual(privacy_response.status_code, 200)
        self.assertContains(terms_response, "Terms of Service")
        self.assertContains(terms_response, "pending legal review")
        self.assertContains(terms_response, "intended jurisdiction for this service is the Philippines")
        self.assertContains(privacy_response, "Privacy Policy")
        self.assertContains(privacy_response, "pending confirmation")
        self.assertContains(privacy_response, "Google Maps")

        for response in (terms_response, privacy_response):
            self.assertContains(response, 'href="/terms/"')
            self.assertContains(response, 'href="/privacy/"')

        self.assertContains(terms_response, 'href="/terms/" aria-current="page"')
        self.assertContains(privacy_response, 'href="/privacy/" aria-current="page"')


class GuestNavigationCurrentStateTests(TestCase):
    def test_guest_auth_navigation_highlights_current_page(self):
        login_response = self.client.get(reverse("accounts:login"))
        signup_response = self.client.get(reverse("accounts:signup"))

        self.assertContains(login_response, 'href="/accounts/login/" aria-current="page"')
        self.assertContains(signup_response, 'href="/accounts/signup/" aria-current="page"')


class NotFoundPageTests(TestCase):
    @override_settings(DEBUG=False)
    def test_unknown_url_returns_branded_not_found_page(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "We couldn’t find that page.", status_code=404)
        self.assertContains(response, "Back to home", status_code=404)
        self.assertContains(response, reverse("core:home"), status_code=404)

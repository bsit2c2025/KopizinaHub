from django.test import TestCase, override_settings
from django.urls import reverse


class LandingPageFooterTests(TestCase):
    def test_contact_and_social_links_are_present_in_shared_footer(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.status_code, 200)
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


class NotFoundPageTests(TestCase):
    @override_settings(DEBUG=False)
    def test_unknown_url_returns_branded_not_found_page(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "We couldn’t find that page.", status_code=404)
        self.assertContains(response, "Back to home", status_code=404)
        self.assertContains(response, reverse("core:home"), status_code=404)

from django.test import TestCase, override_settings
from django.urls import reverse


class NotFoundPageTests(TestCase):
    @override_settings(DEBUG=False)
    def test_unknown_url_returns_branded_not_found_page(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "We couldn’t find that page.", status_code=404)
        self.assertContains(response, "Back to home", status_code=404)
        self.assertContains(response, reverse("core:home"), status_code=404)

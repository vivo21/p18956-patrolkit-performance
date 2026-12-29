from django.conf import settings
from django.test import SimpleTestCase


class SmokeTests(SimpleTestCase):
    def test_timezone_is_utc(self):
        self.assertEqual(settings.TIME_ZONE, "UTC")
        self.assertTrue(settings.USE_TZ)

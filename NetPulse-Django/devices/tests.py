from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Device


class DeviceTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(
            device_id="RTR-101",
            device_name="Chennai-Core-Router",
            device_type="Router",
            ip_address="192.168.10.10",
            status="Online",
            location="Chennai",
        )

    def test_defaults_uniqueness_and_string(self):
        offline = Device.objects.create(
            device_id="RTR-102",
            device_name="Offline Router",
            device_type="Router",
            ip_address="192.168.10.11",
            status="Offline",
            location="Mumbai",
        )
        self.assertEqual(str(self.device), "RTR-101 - Chennai-Core-Router")
        self.assertEqual(offline.status, "Offline")
        with self.assertRaises(Exception):
            Device.objects.create(
                device_id="RTR-101",
                device_name="Duplicate",
                device_type="Router",
                ip_address="192.168.10.12",
                location="Chennai",
            )

    def test_dashboard_counts(self):
        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_devices"], 1)
        self.assertEqual(response.context["online_count"], 1)
        self.assertEqual(response.context["offline_count"], 0)
        self.assertEqual(response.context["location_count"], 1)

    def test_inventory_search_filters_and_empty_state(self):
        response = self.client.get(reverse("devices:device_list"), {"search": "Chennai", "status": "Online"})
        self.assertContains(response, "Chennai-Core-Router")

        empty = self.client.get(reverse("devices:device_list"), {"search": "NoSuchDevice"})
        self.assertContains(empty, "No devices found")


class SeedCommandTests(TestCase):
    def test_seed_is_idempotent_and_preserves_existing_records(self):
        existing = Device.objects.create(
            device_id="CUSTOM-1",
            device_name="Learner Device",
            device_type="Server",
            ip_address="10.0.0.10",
            status="Online",
            location="Chennai",
        )

        call_command("seed_devices")
        call_command("seed_devices")

        self.assertTrue(Device.objects.filter(pk=existing.pk).exists())
        self.assertEqual(Device.objects.count(), 16)
        self.assertEqual(Device.objects.filter(status="Online").count(), 12)
        self.assertEqual(Device.objects.filter(status="Offline").count(), 4)

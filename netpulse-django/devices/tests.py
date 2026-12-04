from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Device


class DeviceModelTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(
            device_id="RTR-001",
            device_name="Core Router",
            device_type=Device.DeviceType.ROUTER,
            ip_address="192.168.1.1",
            location="Chennai",
        )

    def test_default_and_string_representation(self):
        self.assertEqual(self.device.status, Device.Status.ONLINE)
        self.assertEqual(str(self.device), "RTR-001 - Core Router")
        self.assertIsNotNone(self.device.created_at)

    def test_device_id_is_unique(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Device.objects.create(
                device_id="RTR-001",
                device_name="Another Router",
                device_type=Device.DeviceType.ROUTER,
                ip_address="192.168.1.2",
                location="Mumbai",
            )

    def test_device_is_registered_with_admin(self):
        self.assertTrue(admin.site.is_registered(Device))


class DashboardTests(TestCase):
    def test_empty_dashboard_and_inventory(self):
        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.context["summary"], {"total": 0, "online": 0, "offline": 0, "locations": 0})
        self.assertContains(response, reverse("admin:devices_device_add"))
        self.assertContains(self.client.get(reverse("devices:device_list")), "No devices match")

    def test_counts_search_and_combined_filters(self):
        Device.objects.create(device_id="RTR-1", device_name="Core Router", device_type="Router", ip_address="192.168.10.1", status="Online", location="Chennai")
        Device.objects.create(device_id="SW-2", device_name="Floor Switch", device_type="Switch", ip_address="192.168.10.2", status="Offline", location="Chennai")
        Device.objects.create(device_id="RTR-3", device_name="Branch Router", device_type="Router", ip_address="192.168.10.3", status="Offline", location="Mumbai")
        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.context["summary"], {"total": 3, "online": 1, "offline": 2, "locations": 2})

        for search in ("core", "RTR-1", "192.168.10.1", "chennai"):
            response = self.client.get(reverse("devices:device_list"), {"search": search})
            self.assertContains(response, "Core Router")
            self.assertNotContains(response, "Branch Router")

        response = self.client.get(reverse("devices:device_list"), {"search": "router", "device_type": "Router", "status": "Offline"})
        self.assertContains(response, "Branch Router")
        self.assertNotContains(response, "Core Router")
        self.assertNotContains(response, "Floor Switch")
        self.assertContains(response, 'value="Offline" selected')


class DeviceAdminTests(TestCase):
    def test_admin_add_search_filter_change_and_delete(self):
        user = get_user_model().objects.create_superuser(
            username="admin-test", email="test@example.com", password=None
        )
        self.client.force_login(user)
        add_url = reverse("admin:devices_device_add")
        response = self.client.post(add_url, {
            "device_id": "RTR-TEST",
            "device_name": "Test Router",
            "device_type": "Router",
            "ip_address": "192.0.2.1",
            "status": "Online",
            "location": "Chennai",
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        device = Device.objects.get(device_id="RTR-TEST")
        changelist = self.client.get(reverse("admin:devices_device_changelist"), {
            "q": "RTR-TEST", "device_type__exact": "Router", "status__exact": "Online",
        })
        self.assertContains(changelist, "Test Router")
        response = self.client.post(reverse("admin:devices_device_change", args=[device.pk]), {
            "device_id": device.device_id,
            "device_name": "Updated Router",
            "device_type": "Router",
            "ip_address": "192.0.2.1",
            "status": "Offline",
            "location": "Chennai",
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        device.refresh_from_db()
        self.assertEqual(device.status, "Offline")
        response = self.client.post(reverse("admin:devices_device_delete", args=[device.pk]), {"post": "yes"})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Device.objects.filter(pk=device.pk).exists())

    def test_admin_rejects_invalid_address_and_type(self):
        user = get_user_model().objects.create_superuser(
            username="admin-test", email="test@example.com", password=None
        )
        self.client.force_login(user)
        response = self.client.post(reverse("admin:devices_device_add"), {
            "device_id": "INVALID",
            "device_name": "Invalid device",
            "device_type": "Firewall",
            "ip_address": "not-an-address",
            "status": "Online",
            "location": "Chennai",
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("device_type", response.context["adminform"].form.errors)
        self.assertIn("ip_address", response.context["adminform"].form.errors)
        self.assertFalse(Device.objects.filter(device_id="INVALID").exists())


class SeedDevicesTests(TestCase):
    def test_seed_counts_and_repeatability(self):
        output = StringIO()
        call_command("seed_devices", stdout=output)
        self.assertIn("Created: 15; existing: 0; current total: 15", output.getvalue())
        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
        self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
        self.assertEqual(Device.objects.values("location").distinct().count(), 5)
        for device_type in Device.DeviceType.values:
            self.assertEqual(Device.objects.filter(device_type=device_type).count(), 5)
        output = StringIO()
        call_command("seed_devices", stdout=output)
        self.assertIn("Created: 0; existing: 15; current total: 15", output.getvalue())
        self.assertEqual(Device.objects.count(), 15)

    def test_existing_records_are_not_overwritten(self):
        original = Device.objects.create(
            device_id="RTR-001",
            device_name="Learner's router",
            device_type=Device.DeviceType.ROUTER,
            ip_address="10.0.0.1",
            location="Delhi",
            status=Device.Status.OFFLINE,
        )
        Device.objects.create(
            device_id="CUSTOM",
            device_name="Learner's server",
            device_type=Device.DeviceType.SERVER,
            ip_address="10.0.0.2",
            location="Delhi",
        )
        output = StringIO()
        call_command("seed_devices", stdout=output)
        original.refresh_from_db()
        self.assertEqual((original.device_name, original.ip_address, original.location, original.status), ("Learner's router", "10.0.0.1", "Delhi", "Offline"))
        self.assertEqual(Device.objects.count(), 16)
        self.assertIn("Created: 14; existing: 1; current total: 16", output.getvalue())

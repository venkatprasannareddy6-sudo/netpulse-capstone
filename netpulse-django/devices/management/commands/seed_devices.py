from django.core.management.base import BaseCommand
from django.db import transaction

from devices.models import Device


DEMO_DEVICES = (
    ("RTR-001", "Chennai Core Router", "Router", "192.168.10.11", "Online", "Chennai"),
    ("RTR-002", "Bengaluru Branch Router", "Router", "192.168.10.12", "Offline", "Bengaluru"),
    ("RTR-003", "Hyderabad Edge Router", "Router", "192.168.10.13", "Online", "Hyderabad"),
    ("RTR-004", "Coimbatore Office Router", "Router", "192.168.10.14", "Online", "Coimbatore"),
    ("RTR-005", "Mumbai Lab Router", "Router", "192.168.10.15", "Offline", "Mumbai"),
    ("SW-001", "Chennai Core Switch", "Switch", "10.20.10.21", "Online", "Chennai"),
    ("SW-002", "Bengaluru Floor Switch", "Switch", "10.20.10.22", "Online", "Bengaluru"),
    ("SW-003", "Hyderabad Branch Switch", "Switch", "10.20.10.23", "Offline", "Hyderabad"),
    ("SW-004", "Coimbatore Lab Switch", "Switch", "10.20.10.24", "Online", "Coimbatore"),
    ("SW-005", "Mumbai Access Switch", "Switch", "10.20.10.25", "Online", "Mumbai"),
    ("SRV-001", "Chennai App Server", "Server", "172.16.10.31", "Online", "Chennai"),
    ("SRV-002", "Bengaluru Database Server", "Server", "172.16.10.32", "Online", "Bengaluru"),
    ("SRV-003", "Hyderabad Backup Server", "Server", "172.16.10.33", "Offline", "Hyderabad"),
    ("SRV-004", "Coimbatore File Server", "Server", "172.16.10.34", "Online", "Coimbatore"),
    ("SRV-005", "Mumbai Monitoring Server", "Server", "172.16.10.35", "Online", "Mumbai"),
)


class Command(BaseCommand):
    help = "Add 15 NetPulse demo devices without changing existing records."

    def handle(self, *args, **options):
        created_count = 0
        with transaction.atomic():
            for device_id, name, device_type, ip, status, location in DEMO_DEVICES:
                _, created = Device.objects.get_or_create(
                    device_id=device_id,
                    defaults={
                        "device_name": name,
                        "device_type": device_type,
                        "ip_address": ip,
                        "status": status,
                        "location": location,
                    },
                )
                created_count += int(created)
            total = Device.objects.count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Created: {created_count}; existing: {len(DEMO_DEVICES) - created_count}; current total: {total}."
            )
        )

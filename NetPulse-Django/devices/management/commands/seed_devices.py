from django.core.management.base import BaseCommand

from devices.models import Device


DEMO_DEVICES = (
    ("RTR-201", "Cisco-Core-Router-01", "Router", "192.168.60.11", "Online", "Chennai"),
    ("RTR-202", "Branch-Router-02", "Router", "192.168.60.12", "Offline", "Bengaluru"),
    ("RTR-203", "Office-Router-03", "Router", "192.168.60.13", "Online", "Hyderabad"),
    ("RTR-204", "Edge-Router-04", "Router", "192.168.60.14", "Online", "Coimbatore"),
    ("RTR-205", "Lab-Router-05", "Router", "192.168.60.15", "Offline", "Mumbai"),
    ("SW-201", "Cisco-Edge-Switch-01", "Switch", "10.20.60.21", "Online", "Chennai"),
    ("SW-202", "Floor-Switch-02", "Switch", "10.20.60.22", "Online", "Bengaluru"),
    ("SW-203", "Branch-Switch-03", "Switch", "10.20.60.23", "Offline", "Hyderabad"),
    ("SW-204", "Lab-Switch-04", "Switch", "10.20.60.24", "Online", "Coimbatore"),
    ("SW-205", "Access-Switch-05", "Switch", "10.20.60.25", "Online", "Mumbai"),
    ("SRV-201", "App-Server-01", "Server", "172.16.60.31", "Online", "Chennai"),
    ("SRV-202", "Database-Server-02", "Server", "172.16.60.32", "Online", "Bengaluru"),
    ("SRV-203", "Backup-Server-03", "Server", "172.16.60.33", "Offline", "Hyderabad"),
    ("SRV-204", "File-Server-04", "Server", "172.16.60.34", "Online", "Coimbatore"),
    ("SRV-205", "Monitoring-Server-05", "Server", "172.16.60.35", "Online", "Mumbai"),
)


class Command(BaseCommand):
    help = "Seed 15 NetPulse demo devices idempotently"

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0

        for device_id, device_name, device_type, ip_address, status, location in DEMO_DEVICES:
            device, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    "device_name": device_name,
                    "device_type": device_type,
                    "ip_address": ip_address,
                    "status": status,
                    "location": location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: created={created_count}, existing={existing_count}, "
                f"current_total={Device.objects.count()}"
            )
        )

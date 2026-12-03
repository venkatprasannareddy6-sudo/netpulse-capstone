import re
from collections.abc import Iterable
from uuid import UUID

DEVICE_ID_PREFIX = "RTR"
FIRST_DEVICE_NUMBER = 201
_NAMESPACE = 0x4E455450554C5345
_LOWER_64_BITS = (1 << 64) - 1
DEVICE_ID_PATH_PATTERN = (
    r"^(?:RTR-[0-9]{3,}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|[0-9a-fA-F]{32})$"
)


def make_device_uuid(number: int) -> UUID:
    if not 0 <= number <= _LOWER_64_BITS:
        raise ValueError("Device number is outside the supported range")
    return UUID(int=(_NAMESPACE << 64) | number)


def device_number(device_id: UUID) -> int | None:
    if device_id.int >> 64 != _NAMESPACE:
        return None
    return device_id.int & _LOWER_64_BITS


def format_device_id(device_id: UUID) -> str:
    number = device_number(device_id)
    return f"{DEVICE_ID_PREFIX}-{number:03d}" if number is not None else str(device_id)


def parse_device_id(value: str) -> UUID:
    match = re.fullmatch(r"RTR-([0-9]{3,})", value)
    if match is not None:
        return make_device_uuid(int(match.group(1)))
    return UUID(value)


def next_device_id(device_ids: Iterable[UUID]) -> UUID:
    highest = FIRST_DEVICE_NUMBER - 1
    for existing_id in device_ids:
        number = device_number(existing_id)
        if number is not None:
            highest = max(highest, number)
    return make_device_uuid(highest + 1)
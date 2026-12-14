"""Decode Aquael BT Bluetooth advertisements."""

from collections.abc import Mapping
from dataclasses import dataclass

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_last_service_info,
    async_scanner_devices_by_address,
)
from homeassistant.core import HomeAssistant

from .const import (
    DEVICE_TYPE_FLOW_HEATER,
    DEVICE_TYPE_ULTRAMAX,
    MIN_PAYLOAD_LENGTH,
    MODEL_FLOW_HEATER,
    MODEL_ULTRAMAX,
    SERVICE_DATA_UUID,
)


@dataclass(frozen=True, slots=True)
class AquaelAdvertisement:
    """Decoded Aquael advertisement."""

    address: str
    device_type: int
    model: str
    temperature: float | None = None
    rssi: int | None = None


def parse_advertisement(
    service_info: BluetoothServiceInfoBleak,
) -> AquaelAdvertisement | None:
    """Parse a supported Aquael service-data advertisement."""
    return _parse_service_data(
        service_info.address, service_info.service_data, service_info.rssi
    )


def _parse_service_data(
    address: str, service_data: Mapping[str, bytes], rssi: int | None
) -> AquaelAdvertisement | None:
    """Decode the Aquael service data of one advertisement."""
    payload = service_data.get(SERVICE_DATA_UUID)
    if payload is None or len(payload) < MIN_PAYLOAD_LENGTH:
        return None
    if payload[0:2] != b"AQ":
        return None

    device_type = payload[10]
    if device_type == DEVICE_TYPE_FLOW_HEATER:
        model = MODEL_FLOW_HEATER
        raw_temperature = int.from_bytes(payload[16:18], "little")
        temperature = raw_temperature / 100.0
        if not 0.0 <= temperature <= 50.0:
            temperature = None
    elif device_type == DEVICE_TYPE_ULTRAMAX:
        model = MODEL_ULTRAMAX
        temperature = None
    else:
        return None

    return AquaelAdvertisement(
        address=address,
        device_type=device_type,
        model=model,
        temperature=temperature,
        rssi=rssi,
    )


def async_find_advertisement(
    hass: HomeAssistant, address: str
) -> AquaelAdvertisement | None:
    """Find a supported Aquael advertisement Home Assistant has seen.

    Not every packet from the device carries the Aquael service data: a proxy
    can report a packet with only the device name as the most recent one. So
    the most recent advertisement alone is not enough to identify the device.
    Also check what each scanner saw last, and finally the advertised name.
    """
    service_info = async_last_service_info(hass, address, connectable=False)
    if service_info is not None and (parsed := parse_advertisement(service_info)):
        return parsed

    for device in async_scanner_devices_by_address(hass, address, connectable=False):
        adv = device.advertisement
        if parsed := _parse_service_data(address, adv.service_data, adv.rssi):
            return parsed

    if service_info is not None and service_info.name == MODEL_ULTRAMAX:
        return AquaelAdvertisement(
            address=address,
            device_type=DEVICE_TYPE_ULTRAMAX,
            model=MODEL_ULTRAMAX,
            rssi=service_info.rssi,
        )
    return None

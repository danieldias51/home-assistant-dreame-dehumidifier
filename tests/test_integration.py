"""Unit tests for Dreame Dehumidifier mappings and protocol helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
PKG_DIR = ROOT / "custom_components" / "dreame_dehumidifier"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _install_ha_stubs() -> None:
    """Install minimal Home Assistant & protocol dependency stubs for offline unit tests."""
    if "homeassistant" in sys.modules:
        return

    # Stub optional crypto/mqtt deps if not present in the local test environment
    for dep_name in ("certifi", "Crypto", "Crypto.Cipher", "Crypto.Util", "Crypto.Util.Padding", "cryptography",
                     "cryptography.x509", "cryptography.x509.verification", "cryptography.hazmat",
                     "cryptography.hazmat.primitives", "cryptography.hazmat.primitives.asymmetric",
                     "cryptography.hazmat.primitives.ciphers", "cryptography.hazmat.primitives.ciphers.aead",
                     "cryptography.hazmat.primitives.serialization", "cryptography.utils",
                     "OpenSSL", "OpenSSL.crypto", "paho", "paho.mqtt", "paho.mqtt.client"):
        if dep_name not in sys.modules:
            try:
                __import__(dep_name)
            except ImportError:
                mod = types.ModuleType(dep_name)
                if dep_name == "paho.mqtt.client":
                    mod.Client = type("Client", (), {})
                elif dep_name == "paho.mqtt":
                    mod.__version__ = "2.0.0"
                elif dep_name == "cryptography.utils":
                    mod.CryptographyDeprecationWarning = DeprecationWarning
                elif dep_name == "cryptography.x509.verification":
                    mod.PolicyBuilder = object
                    mod.Store = object
                elif dep_name == "OpenSSL.crypto":
                    mod.X509 = object
                    mod.X509Store = object
                    mod.X509StoreContext = object
                elif dep_name == "Crypto.Cipher":
                    mod.AES = object
                elif dep_name == "Crypto.Util.Padding":
                    mod.pad = lambda b, n: b
                elif dep_name == "cryptography.hazmat.primitives.ciphers.aead":
                    mod.AESGCM = object
                    mod.ChaCha20Poly1305 = object
                elif dep_name == "cryptography.hazmat.primitives.asymmetric":
                    mod.x25519 = object
                    mod.ec = object
                    mod.padding = object
                elif dep_name == "cryptography.hazmat.primitives.serialization":
                    mod.Encoding = object
                    mod.PublicFormat = object
                elif dep_name == "cryptography.hazmat.primitives":
                    mod.hashes = object
                elif dep_name == "cryptography":
                    mod.x509 = object
                sys.modules[dep_name] = mod

    ha = types.ModuleType("homeassistant")
    sys.modules["homeassistant"] = ha

    for sub in (
        "homeassistant.config_entries",
        "homeassistant.const",
        "homeassistant.core",
        "homeassistant.exceptions",
        "homeassistant.helpers",
        "homeassistant.helpers.update_coordinator",
        "homeassistant.helpers.device_registry",
        "homeassistant.helpers.entity_platform",
        "homeassistant.components",
        "homeassistant.components.humidifier",
        "homeassistant.components.sensor",
        "homeassistant.components.binary_sensor",
        "homeassistant.components.select",
        "homeassistant.components.switch",
        "homeassistant.components.number",
    ):
        sys.modules[sub] = types.ModuleType(sub)

    sys.modules["homeassistant.config_entries"].ConfigEntry = type("ConfigEntry", (), {})
    sys.modules["homeassistant.const"].CONF_PASSWORD = "password"
    sys.modules["homeassistant.const"].CONF_USERNAME = "username"
    sys.modules["homeassistant.core"].HomeAssistant = object
    sys.modules["homeassistant.core"].callback = lambda fn: fn
    sys.modules["homeassistant.exceptions"].ConfigEntryAuthFailed = type("ConfigEntryAuthFailed", (Exception,), {})
    sys.modules["homeassistant.exceptions"].HomeAssistantError = type("HomeAssistantError", (Exception,), {})

    class _DummyCoordinator:
        def __class_getitem__(cls, item):
            return cls

    sys.modules["homeassistant.helpers.update_coordinator"].DataUpdateCoordinator = _DummyCoordinator
    sys.modules["homeassistant.helpers.update_coordinator"].UpdateFailed = type("UpdateFailed", (Exception,), {})

    pkg = types.ModuleType("custom_components.dreame_dehumidifier")
    pkg.__path__ = [str(PKG_DIR)]
    sys.modules["custom_components"] = types.ModuleType("custom_components")
    sys.modules["custom_components"].__path__ = [str(PKG_DIR.parent)]
    sys.modules["custom_components.dreame_dehumidifier"] = pkg


_install_ha_stubs()
const = _load_module("custom_components.dreame_dehumidifier.const", PKG_DIR / "const.py")
cloud = _load_module("custom_components.dreame_dehumidifier.cloud", PKG_DIR / "cloud.py")
coordinator = _load_module("custom_components.dreame_dehumidifier.coordinator", PKG_DIR / "coordinator.py")


class TestDreameDehumidifier(unittest.TestCase):
    """Verify property constants, signing, and MQTT payload parsing."""

    def test_constants_consistency(self) -> None:
        self.assertEqual(const.MODE_ID_TO_NAME[const.MODE_AUTO], "auto")
        self.assertEqual(const.MODE_NAME_TO_ID["clothes_dry"], const.MODE_CLOTHES_DRY)
        self.assertEqual(const.FAN_ID_TO_NAME[const.FAN_LOW], "low")
        self.assertEqual(const.FAN_NAME_TO_ID["high"], const.FAN_HIGH)
        self.assertIn(const.PROP_HUMIDITY, const.ALL_PROPERTIES)
        self.assertIn(const.PROP_PLASMA, const.ALL_PROPERTIES)
        self.assertEqual(const.FAULT_WATER_TANK_FULL, 1)
        self.assertEqual(len(set(const.ALL_PROPERTIES)), len(const.ALL_PROPERTIES))

    def test_parse_mqtt_properties_changed(self) -> None:
        payload = {
            "id": 86,
            "method": "properties_changed",
            "params": [
                {"siid": 2, "piid": 3, "value": 2, "did": "-123456789"},
                {"siid": 2, "piid": 4, "value": 1, "did": "-123456789"},
                {"siid": 2, "piid": 5, "value": 30, "did": "-123456789"},
            ],
        }
        parsed = coordinator.parse_mqtt_payload(payload)
        self.assertEqual(parsed, {(2, 3): 2, (2, 4): 1, (2, 5): 30})

    def test_parse_mqtt_event_occured(self) -> None:
        payload = {
            "id": 55,
            "method": "event_occured",
            "params": {
                "arguments": [{"piid": 2, "value": 68}, {"piid": 3, "value": 18}],
                "did": -123456789,
                "siid": 3,
                "eiid": 1,
            },
        }
        parsed = coordinator.parse_mqtt_payload(payload)
        self.assertEqual(parsed, {(3, 2): 68, (3, 3): 18})

    def test_protocol_signing_and_rpc_helpers(self) -> None:
        proto = cloud.DreameHomeCloudProtocol("user@example.com", "secret", "dreame", "eu", did="-123456789")
        proto._strings = ["_"] * 91
        proto._strings[63] = "sign"
        proto._strings[64] = "timestamp"
        proto._cid = b"0123456789abcdef"

        signed = proto._signed({"did": "-123456789", "flag": True, "nested": {"a": 1}})
        self.assertIn("sign", signed)
        self.assertIn("timestamp", signed)
        self.assertEqual(len(signed["sign"]), 32)

        sent: list[tuple[str, object]] = []

        def fake_send(method: str, params: object, retry_count: int = 2, timeout: float | None = None):
            sent.append((method, params))
            if method == "get_properties":
                return [{"siid": 2, "piid": 5, "code": 0, "value": 55}]
            return [{"siid": 2, "piid": 5, "code": 0}]

        proto.send = fake_send  # type: ignore[method-assign]
        self.assertEqual(proto.get_properties([(2, 5)]), {(2, 5): 55})
        self.assertTrue(proto.set_property(2, 5, 55))
        self.assertEqual(sent[0][0], "get_properties")
        self.assertEqual(sent[1][0], "set_properties")


    def test_resolve_operating_state_and_air_drying(self) -> None:
        self.assertEqual(
            coordinator.resolve_operating_state({const.PROP_STATUS: const.STATUS_STANDBY, const.PROP_AIR_DRY_REMAINING: 0}),
            "standby",
        )
        self.assertEqual(
            coordinator.resolve_operating_state({const.PROP_STATUS: const.STATUS_STANDBY, const.PROP_AIR_DRY_REMAINING: 2379}),
            "air_drying",
        )
        self.assertEqual(
            coordinator.resolve_operating_state({const.PROP_STATUS: const.STATUS_PREHEATING, const.PROP_PREHEATING: 1}),
            "preheating",
        )
        self.assertEqual(
            coordinator.resolve_operating_state({const.PROP_STATUS: const.STATUS_PREHEATING, const.PROP_PREHEATING: 0}),
            "working",
        )
        self.assertEqual(
            coordinator.resolve_operating_state({const.PROP_STATUS: const.STATUS_WORKING, const.PROP_AIR_DRY_REMAINING: 0}),
            "working",
        )
        self.assertFalse(
            coordinator.is_air_drying({const.PROP_AIR_DRY_REMAINING: 0, const.PROP_AIR_DRY_MAINT: 0, const.PROP_STATUS: const.STATUS_STANDBY})
        )
        self.assertTrue(
            coordinator.is_air_drying({const.PROP_AIR_DRY_REMAINING: 2400, const.PROP_AIR_DRY_MAINT: 0, const.PROP_STATUS: const.STATUS_STANDBY})
        )
        self.assertTrue(
            coordinator.is_air_drying({const.PROP_AIR_DRY_REMAINING: 0, const.PROP_AIR_DRY_MAINT: 1, const.PROP_STATUS: const.STATUS_STANDBY})
        )


if __name__ == "__main__":
    unittest.main()

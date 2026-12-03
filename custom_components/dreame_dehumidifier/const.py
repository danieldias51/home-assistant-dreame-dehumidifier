"""Constants and MIoT property definitions for Dreame Dehumidifier."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "dreame_dehumidifier"

CONF_COUNTRY: Final = "country"
CONF_ACCOUNT_TYPE: Final = "account_type"
CONF_DID: Final = "did"
CONF_MODEL: Final = "model"
CONF_MAC: Final = "mac"
CONF_AUTH_KEY: Final = "auth_key"

DEFAULT_COUNTRY: Final = "eu"
DEFAULT_ACCOUNT_TYPE: Final = "dreame"
DEFAULT_POLL_INTERVAL_SECONDS: Final = 300

COUNTRIES: Final = ["eu", "us", "cn", "sg", "ru", "kr"]
ACCOUNT_TYPES: Final = ["dreame", "mova", "trouver"]

MODEL_PREFIX_DEHUM: Final = "dreame.dehum."
SUPPORTED_MODELS: Final = {
    "dreame.dehum.u2512": "Dreame Dehumidifier DD20",
}

# MIoT (siid, piid) property tuples for dreame.dehum.u2512
PROP_SERIAL_NUMBER: Final = (1, 5)

PROP_STATUS: Final = (2, 1)
PROP_FAULT: Final = (2, 2)
PROP_MODE: Final = (2, 3)
PROP_FAN_SPEED: Final = (2, 4)
PROP_TARGET_HUMIDITY: Final = (2, 5)
PROP_AUTO_DRY: Final = (2, 6)
PROP_AIR_DRY_REMAINING: Final = (2, 7)
PROP_AIR_DRY_MAINT: Final = (2, 10)

PROP_HUMIDITY: Final = (3, 2)
PROP_TEMPERATURE: Final = (3, 3)

PROP_KEYPRESS_TONE: Final = (4, 1)
PROP_CHILD_LOCK: Final = (5, 1)

PROP_TIMER_ENABLED: Final = (7, 1)
PROP_TIMER_SET: Final = (7, 2)
PROP_TIMER_REMAINING: Final = (7, 4)
PROP_PREHEATING: Final = (7, 5)
PROP_PLASMA: Final = (7, 6)
PROP_SWING: Final = (7, 7)
PROP_AIR_DRY_DURATION: Final = (7, 8)

ALL_PROPERTIES: Final = [
    PROP_SERIAL_NUMBER,
    PROP_STATUS,
    PROP_FAULT,
    PROP_MODE,
    PROP_FAN_SPEED,
    PROP_TARGET_HUMIDITY,
    PROP_AUTO_DRY,
    PROP_AIR_DRY_REMAINING,
    PROP_AIR_DRY_MAINT,
    PROP_HUMIDITY,
    PROP_TEMPERATURE,
    PROP_KEYPRESS_TONE,
    PROP_CHILD_LOCK,
    PROP_TIMER_ENABLED,
    PROP_TIMER_SET,
    PROP_TIMER_REMAINING,
    PROP_PREHEATING,
    PROP_PLASMA,
    PROP_SWING,
    PROP_AIR_DRY_DURATION,
]

# Operating states (siid=2, piid=1) from Dreame keyDefine
STATUS_WORKING: Final = 1
STATUS_STANDBY: Final = 2
STATUS_PREHEATING: Final = 3
STATUS_AIR_DRYING: Final = -1

STATUS_MAP: Final = {
    STATUS_WORKING: "working",
    STATUS_STANDBY: "standby",
    STATUS_PREHEATING: "preheating",
    STATUS_AIR_DRYING: "air_drying",
}

# Modes (siid=2, piid=3)
MODE_AUTO: Final = 0
MODE_SLEEP: Final = 1
MODE_CLOTHES_DRY: Final = 2
MODE_CUSTOM: Final = 3

MODE_ID_TO_NAME: Final = {
    MODE_AUTO: "auto",
    MODE_SLEEP: "sleep",
    MODE_CLOTHES_DRY: "clothes_dry",
    MODE_CUSTOM: "custom",
}
MODE_NAME_TO_ID: Final = {v: k for k, v in MODE_ID_TO_NAME.items()}

# Fan speeds (siid=2, piid=4)
FAN_LOW: Final = 0
FAN_HIGH: Final = 1

FAN_ID_TO_NAME: Final = {
    FAN_LOW: "low",
    FAN_HIGH: "high",
}
FAN_NAME_TO_ID: Final = {v: k for k, v in FAN_ID_TO_NAME.items()}

MIN_HUMIDITY: Final = 30
MAX_HUMIDITY: Final = 80
MAX_TIMER_HOURS: Final = 24

# Fault codes (siid=2, piid=2)
FAULT_NONE: Final = 0
FAULT_WATER_TANK_FULL: Final = 1

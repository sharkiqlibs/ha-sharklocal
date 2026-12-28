"""Constants for the Shark Local integration."""

from datetime import timedelta

DOMAIN = "shark_local"
DEFAULT_NAME = "Shark Vacuum"
MANUFACTURER = "Shark"

CONF_REST_MAPPING = "rest_mapping"
CONF_MQTT_MAPPING = "mqtt_mapping"
CONF_REPROBE = "reprobe"

SERVICE_REPROBE = "reprobe"

HOST_UNIQUE_ID_PREFIX = "host"
MAC_UNIQUE_ID_PREFIX = "mac"

STATUS_UPDATE_INTERVAL = timedelta(seconds=5)
DETAILS_UPDATE_INTERVAL = timedelta(minutes=2)

ISSUE_TRACKER = "https://github.com/sharkiqlibs/sharklocal/issues"

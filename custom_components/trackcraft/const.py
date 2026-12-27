"""Konstanten der TrackCraft-Integration."""

import logging
from datetime import timedelta

DOMAIN = "trackcraft"
LOGGER = logging.getLogger(__package__)

CONF_CA = "ca_certificate"
CONF_INTERVAL = "interval_minutes"
CONF_SETUP_CODE = "setup_code"
CONF_SPORTS = "sports"

SPORTS = ("cycling", "ebike", "running", "skiing", "swimming", "studio")

DEFAULT_INTERVAL = 15
MIN_INTERVAL = 5
MAX_INTERVAL = 1440


def interval(minutes: float) -> timedelta:
    """Abfrageabstand, nie unter dem Mindestabstand (B1)."""
    return timedelta(minutes=max(MIN_INTERVAL, minutes))

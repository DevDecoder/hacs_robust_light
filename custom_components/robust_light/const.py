"""Constants for the Robust Light integration."""

DOMAIN = "robust_light"

CONF_TARGET_LIGHT = "target_light"
CONF_NAME = "name"

# Options
CONF_HIDE_ORIGINAL = "hide_original"
CONF_SPLIT_COMMANDS = "split_commands"
CONF_SPLIT_DELAY_MS = "split_delay_ms"
CONF_MAX_RETRIES = "max_retries"
CONF_INITIAL_RETRY_DELAY = "initial_retry_delay"
CONF_BRIGHTNESS_TOLERANCE = "brightness_tolerance"

# Defaults
DEFAULT_HIDE_ORIGINAL = True
DEFAULT_SPLIT_COMMANDS = True
DEFAULT_SPLIT_DELAY_MS = 100
DEFAULT_MAX_RETRIES = 3
DEFAULT_INITIAL_RETRY_DELAY = 0.5
DEFAULT_BRIGHTNESS_TOLERANCE = 3

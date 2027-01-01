"""Integration constants."""
DOMAIN = "govee_sync_box"
MODEL = "H6604"
DEFAULT_NAMES = {p: f"HDMI {p}" for p in range(1, 5)}
PLATFORMS = ("media_player", "binary_sensor", "switch")

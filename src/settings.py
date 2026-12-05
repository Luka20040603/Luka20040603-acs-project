"""Loading and saving the player's settings to settings.json."""

import json
import os

SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "settings.json")

DEFAULT_SETTINGS = {
    "fullscreen": True,
    "show_fps": False,
    "music_volume": 50,
}


def load_settings(path=SETTINGS_PATH):
    """Return the saved settings, using defaults for anything missing or invalid."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        with open(path, encoding="utf-8") as file:
            saved = json.load(file)
    except (OSError, ValueError):
        return settings
    if not isinstance(saved, dict):
        return settings

    for key in ("fullscreen", "show_fps"):
        if isinstance(saved.get(key), bool):
            settings[key] = saved[key]

    volume = saved.get("music_volume")
    if isinstance(volume, int) and not isinstance(volume, bool):
        settings["music_volume"] = max(0, min(100, volume))

    return settings


def save_settings(settings, path=SETTINGS_PATH):
    """Write the settings to disk."""
    with open(path, "w", encoding="utf-8") as file:
        json.dump(settings, file, indent=2)

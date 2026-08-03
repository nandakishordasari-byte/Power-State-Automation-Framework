import os
import json

DEFAULT_CONFIG_PATH = "config.json"

DEFAULT_SETTINGS = {
    "default_state": "sleep",
    "cycles": 1,
    "wait_before_seconds": 10,
    "wait_after_seconds": 10,
    "log_dir": "logs",
    "log_file": "power_test.log",
    "reports_dir": "reports"
}

class PowerTestConfig:
    """
    Manages loading, validating, and saving the framework configuration.
    Uses JSON format for ease of reading and structured configuration.
    """
    def __init__(self, config_path: str = DEFAULT_CONFIG_PATH):
        self.config_path = config_path
        self.settings = DEFAULT_SETTINGS.copy()
        self.load()

    def load(self):
        """
        Loads settings from config.json. Creates the file with default values if missing.
        """
        if not os.path.exists(self.config_path):
            self.save()
            return

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                # Merge loaded settings into default settings to ensure any missing key is preserved
                for key, val in DEFAULT_SETTINGS.items():
                    self.settings[key] = loaded.get(key, val)
        except Exception:
            # Fallback to defaults if parsing fails
            self.settings = DEFAULT_SETTINGS.copy()

    def save(self):
        """
        Saves current settings to the config file.
        """
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4)
        except Exception as e:
            print(f"Warning: Failed to save config to {self.config_path}: {e}")

    @property
    def default_state(self) -> str:
        return self.settings.get("default_state", "sleep")

    @property
    def cycles(self) -> int:
        return int(self.settings.get("cycles", 1))

    @property
    def wait_before_seconds(self) -> int:
        return int(self.settings.get("wait_before_seconds", 10))

    @property
    def wait_after_seconds(self) -> int:
        return int(self.settings.get("wait_after_seconds", 10))

    @property
    def log_dir(self) -> str:
        return self.settings.get("log_dir", "logs")

    @property
    def log_file(self) -> str:
        return self.settings.get("log_file", "power_test.log")

    @property
    def reports_dir(self) -> str:
        return self.settings.get("reports_dir", "reports")

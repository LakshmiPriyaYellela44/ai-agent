import os
from dotenv import load_dotenv
from src.exceptions import ConfigurationError

class ConfigLoader:
    def __init__(self, env_path):
        load_dotenv(env_path)

    def get(self, key):
        return os.getenv(key)

    def get_bool(self, key):
        value = self.get(key)
        return value.lower() in ['true', '1', 't', 'y', 'yes']

    def get_int(self, key):
        try:
            return int(self.get(key))
        except (TypeError, ValueError):
            raise ConfigurationError(f"Expected integer for {key}, got {self.get(key)}")

    def require(self, key):
        value = self.get(key)
        if value is None:
            raise ConfigurationError(f"Configuration key {key} is required but not set.")
        return value
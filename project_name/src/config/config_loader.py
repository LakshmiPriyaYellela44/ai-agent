from python_dotenv import load_dotenv
import os

class ConfigLoader:
    def __init__(self, env_path):
        load_dotenv(env_path)
    
    def get(self, key):
        return os.getenv(key)
    
    def get_bool(self, key):
        return os.getenv(key).lower() in ['true', '1', 't', 'y', 'yes']
    
    def get_int(self, key):
        return int(os.getenv(key))
    
    def require(self, key):
        value = os.getenv(key)
        if value is None:
            raise ValueError(f"Configuration key {key} is required but not set.")
        return value
    
    def get_all(self):
        return {key: os.getenv(key) for key in os.environ.keys()}
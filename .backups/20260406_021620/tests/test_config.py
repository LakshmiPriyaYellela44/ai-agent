import pytest
from src.config.config_loader import ConfigLoader, ConfigurationError

def test_config_loader_requires_key():
    loader = ConfigLoader('.env.test')
    with pytest.raises(ConfigurationError):
        loader.require('MISSING_KEY')
import pytest
from project_name.config.config_loader import ConfigLoader, ConfigurationError

def test_config_loading(config):
    assert config.get('API_KEY') == 'test_key', "API_KEY should be 'test_key'"

def test_config_require(config):
    with pytest.raises(ConfigurationError):
        config.require('MISSING_KEY')
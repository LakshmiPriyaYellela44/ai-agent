import pytest
from project_name.config.config_loader import ConfigLoader

def test_config_loading(config):
    assert config.get('API_KEY') == 'test_api_key', "API_KEY should match the test configuration"

def test_config_require(config):
    with pytest.raises(ValueError):
        config.require('MISSING_KEY')
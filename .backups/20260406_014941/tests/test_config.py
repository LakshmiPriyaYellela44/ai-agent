import pytest
from src.config.config_loader import ConfigLoader

def test_config_loading(config):
    assert config.get('API_KEY') == 'test_key', "API_KEY should be 'test_key'"

def test_config_require(config):
    with pytest.raises(ValueError):
        config.require('MISSING_KEY')
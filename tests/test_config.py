import pytest
from src.config.config_loader import ConfigLoader

def test_config_loader(config_loader):
    assert config_loader.get('TEST_KEY') == 'value', "Should return the correct test key value"
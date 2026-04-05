import pytest
from src.config.config_loader import ConfigLoader

def test_config_loader(config_loader):
    assert config_loader.get('API_KEY') == 'test_key', "API_KEY should be 'test_key'"
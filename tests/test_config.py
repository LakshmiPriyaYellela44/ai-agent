import pytest
from src.config.config_loader import ConfigLoader

def test_config_loader_require(config_loader):
    with pytest.raises(ValueError):
        config_loader.require('NON_EXISTENT_KEY')
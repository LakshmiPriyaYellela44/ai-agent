import pytest
from src.config.config_loader import ConfigLoader

@pytest.fixture
def config_loader():
    return ConfigLoader('.env.test')
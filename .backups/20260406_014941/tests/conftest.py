import pytest
from src.config.config_loader import ConfigLoader

@pytest.fixture
def config():
    return ConfigLoader('.env.test')
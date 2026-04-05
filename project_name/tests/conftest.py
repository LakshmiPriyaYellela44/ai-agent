import pytest
from src.config.config_loader import ConfigLoader

@pytest.fixture(scope='module')
def config_loader():
    return ConfigLoader('.env.test')
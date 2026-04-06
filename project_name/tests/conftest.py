import pytest
from src.config_loader import ConfigLoader

@pytest.fixture(scope='module')
def config():
    return ConfigLoader('.env.test')
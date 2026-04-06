import pytest
from src.config.config_loader import ConfigLoader

@pytest.fixture(scope="session")
def config():
    return ConfigLoader('.env.test')
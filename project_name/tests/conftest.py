import pytest
from project_name.config.config_loader import ConfigLoader

@pytest.fixture(scope='session')
def config():
    return ConfigLoader('.env.test')
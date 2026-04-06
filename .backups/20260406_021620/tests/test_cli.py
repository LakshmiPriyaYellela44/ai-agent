import pytest
from src.main import main

def test_cli_runs():
    assert main() is None  # Placeholder for CLI test
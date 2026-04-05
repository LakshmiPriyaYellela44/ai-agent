import pytest
from src.main import main

def test_main():
    assert main() is None, "main should return None"
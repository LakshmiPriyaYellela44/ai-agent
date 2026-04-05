import pytest
from src.cli import main

def test_cli_init(capsys):
    test_args = ['init']
    with pytest.patch('sys.argv', test_args):
        main()
        captured = capsys.readouterr()
        assert "Initializing the application..." in captured.out
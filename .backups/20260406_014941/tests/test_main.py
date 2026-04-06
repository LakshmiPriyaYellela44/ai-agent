import pytest
from src.main import main

def test_main_run(capsys):
    test_args = ['run']
    with pytest.patch('sys.argv', test_args):
        main()
        captured = capsys.readouterr()
        assert "Running the application..." in captured.out
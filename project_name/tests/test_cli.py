import pytest
from project_name.cli import main

def test_cli_init(capsys):
    test_args = ['--config', '.env.test', 'init']
    with pytest.raises(SystemExit):
        main(test_args)
    captured = capsys.readouterr()
    assert "Initializing the application..." in captured.out

def test_cli_run(capsys):
    test_args = ['--config', '.env.test', 'run']
    with pytest.raises(SystemExit):
        main(test_args)
    captured = capsys.readouterr()
    assert "Running the application..." in captured.out
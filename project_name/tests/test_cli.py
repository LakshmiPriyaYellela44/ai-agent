import pytest
from project_name.cli import main

def test_cli_init(capsys):
    main(['init'])
    captured = capsys.readouterr()
    assert "Initialization complete." in captured.out

def test_cli_run(capsys):
    main(['run'])
    captured = capsys.readouterr()
    assert "Running the application." in captured.out
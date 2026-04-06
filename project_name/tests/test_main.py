import pytest
from project_name.main import main

def test_main_execution(capsys):
    with pytest.raises(SystemExit):
        main()
    captured = capsys.readouterr()
    assert "Command-line interface for project_name." in captured.out
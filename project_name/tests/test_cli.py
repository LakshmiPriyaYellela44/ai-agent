from click.testing import CliRunner
from src.main import cli

def test_cli_init():
    runner = CliRunner()
    result = runner.invoke(cli, ['init'])
    assert result.exit_code == 0
    assert 'API Key:' in result.output
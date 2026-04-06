import click
from src.config.config_loader import ConfigLoader

@click.group()
def cli():
    """Command-line interface for project_name."""
    pass

@cli.command()
def init():
    """Initialize the application."""
    config = ConfigLoader('.env')
    print(f"API Key: {config.require('API_KEY')}")

@cli.command()
def run():
    """Run the application."""
    print("Running the application...")

@cli.command()
def config():
    """Display configuration."""
    config = ConfigLoader('.env')
    print(f"Current configuration: {config.get_all()}")

@cli.command()
def status():
    """Check the status of the application."""
    print("All systems go!")

if __name__ == '__main__':
    cli()
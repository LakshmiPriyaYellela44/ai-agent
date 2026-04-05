from project_name.config.config_loader import ConfigLoader
from project_name.cli import main as cli_main

def main():
    config = ConfigLoader('.env')
    api_key = config.require('API_KEY')
    cli_main()

if __name__ == '__main__':
    main()
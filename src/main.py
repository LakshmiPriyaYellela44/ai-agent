import argparse
from src.config.config_loader import ConfigLoader
from src.utils import retry

def main():
    parser = argparse.ArgumentParser(description="CLI tool for my project.")
    parser.add_argument('--config', type=str, help='Path to the configuration file.')
    args = parser.parse_args()

    config_loader = ConfigLoader(args.config)
    api_key = config_loader.require('API_KEY')
    print(f"API Key: {api_key}")

if __name__ == '__main__':
    main()
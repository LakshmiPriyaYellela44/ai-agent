import argparse
from src.config.config_loader import ConfigLoader
from src.utils import retry, timing

@retry
@timing
def main():
    parser = argparse.ArgumentParser(description="CLI tool for my_project.")
    parser.add_argument('--config', help='Path to configuration file', default='.env')
    args = parser.parse_args()

    config = ConfigLoader(args.config)
    print(f"API Key: {config.require('API_KEY')}")

if __name__ == '__main__':
    main()
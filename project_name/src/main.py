import argparse
from src.utils import setup_logging

def main():
    parser = argparse.ArgumentParser(description='Project Name CLI')
    parser.add_argument('--run', action='store_true', help='Run the application')
    parser.add_argument('--config', type=str, help='Path to configuration file')
    args = parser.parse_args()

    if args.run:
        logger = setup_logging('app')
        logger.info("Application started")
        # Application logic here

if __name__ == '__main__':
    main()
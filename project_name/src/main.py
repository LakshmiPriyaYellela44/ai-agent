import argparse
from src.config.config_loader import ConfigLoader
from src.utils import retry, timing

def main():
    parser = argparse.ArgumentParser(description="CLI tool for my_project.")
    parser.add_argument('--init', action='store_true', help='Initialize the application.')
    parser.add_argument('--run', action='store_true', help='Run the application.')
    parser.add_argument('--config', type=str, help='Configure the application.')
    parser.add_argument('--status', action='store_true', help='Check the status of the application.')
    args = parser.parse_args()

    if args.init:
        print("Application initialized.")
    elif args.run:
        print("Running the application.")
    elif args.config:
        print(f"Configuring the application: {args.config}")
    elif args.status:
        print("Application status: OK.")
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
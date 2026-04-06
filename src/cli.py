import argparse
from src.config.config_loader import ConfigLoader

def main():
    parser = argparse.ArgumentParser(description="Standard Python Boilerplate CLI")
    subparsers = parser.add_subparsers(help='commands', dest='command')

    init_parser = subparsers.add_parser('init', help='Initialize the application')
    run_parser = subparsers.add_parser('run', help='Run the application')
    config_parser = subparsers.add_parser('config', help='Configure the application')
    status_parser = subparsers.add_parser('status', help='Check the status of the application')

    args = parser.parse_args()

    if args.command == 'init':
        print("Initializing the application...")
    elif args.command == 'run':
        print("Running the application...")
    elif args.command == 'config':
        config = ConfigLoader('.env')
        print("Configuration loaded:", config.get('API_KEY'))
    elif args.command == 'status':
        print("Application status: OK")
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
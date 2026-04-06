import argparse
from project_name.config.config_loader import ConfigLoader

def main():
    parser = argparse.ArgumentParser(description="Command-line interface for project_name.")
    parser.add_argument('--config', type=str, help='Path to configuration file.')
    subparsers = parser.add_subparsers(help='Sub-command help')

    # Subcommand: init
    parser_init = subparsers.add_parser('init', help='Initialize the application')
    parser_init.set_defaults(func=init)

    # Subcommand: run
    parser_run = subparsers.add_parser('run', help='Run the application')
    parser_run.set_defaults(func=run)

    args = parser.parse_args()
    if hasattr(args, 'func'):
        args.func(args)
    else:
        parser.print_help()

def init(args):
    print("Initializing the application...")
    # Initialization logic here

def run(args):
    print("Running the application...")
    # Run logic here

if __name__ == '__main__':
    main()
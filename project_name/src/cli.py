import argparse
from project_name.utils import setup_logging

logger = setup_logging('project_name')

def init():
    logger.info("Initialization complete.")

def run():
    logger.info("Running the application.")

def config():
    logger.info("Configuration settings displayed.")

def status():
    logger.info("Status check complete.")

def main():
    parser = argparse.ArgumentParser(description="Command-line interface for project_name.")
    subparsers = parser.add_subparsers(help='sub-command help')

    parser_init = subparsers.add_parser('init', help='Initialize the application')
    parser_init.set_defaults(func=init)

    parser_run = subparsers.add_parser('run', help='Run the application')
    parser_run.set_defaults(func=run)

    parser_config = subparsers.add_parser('config', help='Display config settings')
    parser_config.set_defaults(func=config)

    parser_status = subparsers.add_parser('status', help='Check the application status')
    parser_status.set_defaults(func=status)

    args = parser.parse_args()
    args.func()
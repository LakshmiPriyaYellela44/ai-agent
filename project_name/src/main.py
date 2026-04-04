import argparse
from .modules.example_module import run_example

def main():
    parser = argparse.ArgumentParser(description='Example Project Main Entry Point')
    parser.add_argument('--example', type=str, help='Example argument')
    args = parser.parse_args()
    run_example(args.example)

if __name__ == '__main__':
    main()
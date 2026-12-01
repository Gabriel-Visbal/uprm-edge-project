"""Subproject 1 command-line entry point for the shared UPRM-Edge parser."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from your_interpreter import ParseError, parse, read_program


def main():
    try:
        source = read_program(sys.argv[1:], 'your_parser.py')
    except (OSError, ValueError) as error:
        print(f"Error: {error}")
        return 1

    try:
        parse(source)
    except ParseError as error:
        print(f"Error: {error}")
    else:
        print("Parsed successfully")
    return 0


if __name__ == '__main__':
    sys.exit(main())

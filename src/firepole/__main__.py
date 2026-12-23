"""Command line entry point for Firepole."""

import argparse
import sys

from firepole import __version__


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Arguments without the program name.

    Returns:
        The parsed arguments, with ``minimized`` set when the app should start in the tray.
    """
    parser = argparse.ArgumentParser(prog="firepole")
    parser.add_argument("--version", action="version", version=f"Firepole {__version__}")
    parser.add_argument("--minimized", action="store_true", help="start hidden in the tray")
    return parser.parse_args(argv)


def main() -> int:
    """Run Firepole.

    Returns:
        The process exit code.
    """
    args = parse_args(sys.argv[1:])
    from firepole.app import run  # Imported here so --version answers without loading Qt.

    return run(args.minimized)


if __name__ == "__main__":
    sys.exit(main())

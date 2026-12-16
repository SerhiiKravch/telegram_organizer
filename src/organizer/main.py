"""Command-line entry point."""

import argparse
import sys

from pydantic import ValidationError

from organizer.core.config import Settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Telegram Organizer")
    parser.add_argument(
        "--check-config", action="store_true", help="Validate settings offline"
    )
    parser.parse_args()
    try:
        Settings()
    except ValidationError as error:
        fields = sorted(str(item["loc"][0]) for item in error.errors() if item["loc"])
        print("Invalid configuration: " + ", ".join(fields), file=sys.stderr)
        return 2
    print("Configuration valid.")
    return 0

"""Verify exported session audit JSON without uploading it anywhere."""
import argparse
import json
from pathlib import Path

from src.investigation import verify_export


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    args=parser.parse_args()
    try:
        document=json.loads(args.file.read_text(encoding="utf-8"))
        valid=verify_export(document)
    except (OSError,ValueError,TypeError):
        valid=False
    if not valid:
        print("Invalid or inconsistent audit export.")
        return 1
    print("Internally consistent audit export. Not proof of authenticity or completeness.")
    return 0


if __name__=="__main__":
    raise SystemExit(main())

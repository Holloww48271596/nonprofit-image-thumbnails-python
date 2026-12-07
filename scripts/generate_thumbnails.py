import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.thumbnail_service import ThumbnailRequest, build_client


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a nonprofit image thumbnail")
    parser.add_argument("kind", choices=("receipt", "reminder", "report"))
    parser.add_argument("image", type=Path)
    parser.add_argument("--bucket", default="nonprofit-media")
    args = parser.parse_args()

    client = build_client()
    client.ensure_bucket(args.bucket)
    result = client.create_thumbnail(
        ThumbnailRequest(args.kind, args.image.name, args.image.read_bytes()), args.bucket
    )
    print(f"Created {result['kind']} thumbnail at {result['dimensions'][0]}x{result['dimensions'][1]}")


if __name__ == "__main__":
    main()

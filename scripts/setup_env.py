"""Create a new local configuration without overwriting an existing file."""
import argparse
from pathlib import Path
from secrets import token_hex


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compose", action="store_true", help="Create a separate .env.compose")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    contents = (root / ".env.example").read_text(encoding="utf8")
    for name in ("JWT_SECRET_KEY", "TEMPORAL_DB_PASSWORD"):
        contents = contents.replace(f"{name}=\n", f"{name}={token_hex(32)}\n")
    path = root / (".env.compose" if args.compose else ".env")
    try:
        path.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        raise SystemExit(f"Existing {path.name} preserved. Compare its keys with .env.example.")
    path.write_text(contents, encoding="utf8")
    print(f"Created {path.name}. Keep this file private.")


if __name__ == "__main__":
    main()

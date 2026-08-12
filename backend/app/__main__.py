from __future__ import annotations

import argparse
import getpass
import sys

import uvicorn

from app.config import get_settings
from app.db import Database
from app.security import create_admin


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser(
        "create-admin", help="create or reset an administrator"
    )
    create.add_argument("--username", help="administrator username")
    create.add_argument(
        "--replace", action="store_true", help="replace an existing user's password"
    )
    create.add_argument(
        "--password-stdin",
        action="store_true",
        help="read one password line from stdin instead of prompting",
    )

    serve = commands.add_parser("serve", help="run the API server")
    serve.add_argument("--host", help="listen address (defaults to MONITOR_HOST)")
    serve.add_argument(
        "--port", type=int, help="listen port (defaults to MONITOR_PORT)"
    )
    serve.add_argument(
        "--reload", action="store_true", help="enable development reload"
    )
    return parser


def create_admin_command(args: argparse.Namespace) -> int:
    username = args.username or input("Administrator username: ").strip()
    if args.password_stdin:
        password = read_password_from_stdin()
        if not password:
            print("No password was provided on stdin", file=sys.stderr)
            return 2
    else:
        password = getpass.getpass("Administrator password: ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            print("Passwords do not match", file=sys.stderr)
            return 2

    database = Database(get_settings())
    try:
        database.initialize()
        with database.session_factory() as session:
            user = create_admin(
                session, username, password, replace_existing=args.replace
            )
        print(f"Administrator '{user.username}' is ready.")
        return 0
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        database.close()


def read_password_from_stdin() -> str:
    binary_stream = getattr(sys.stdin, "buffer", None)
    if binary_stream is not None:
        raw = binary_stream.readline()
        try:
            return raw.decode("utf-8-sig").rstrip("\r\n")
        except UnicodeDecodeError:
            return raw.decode(sys.stdin.encoding or "utf-8").rstrip("\r\n")
    return sys.stdin.readline().removeprefix("\ufeff").rstrip("\r\n")


def serve_command(args: argparse.Namespace) -> int:
    settings = get_settings()
    host = args.host or settings.host
    port = args.port or settings.port
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=args.reload,
        workers=1,
        proxy_headers=True,
        forwarded_allow_ips="127.0.0.1",
        timeout_keep_alive=5,
    )
    return 0


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "create-admin":
        return create_admin_command(args)
    if args.command == "serve":
        return serve_command(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

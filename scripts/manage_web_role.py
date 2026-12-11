"""Assign a CineMatch role to an existing account from the local terminal."""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.accounts import Accounts, DB


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    parser.add_argument("role", choices=("admin", "member"))
    args = parser.parse_args()
    try:
        Accounts(os.environ.get("CINEMATCH_ACCOUNTS_DB", DB)).set_role(args.username, args.role)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(f"{args.username}: {args.role}. Đăng nhập lại nếu vừa đổi vai trò.")


if __name__ == "__main__":
    main()

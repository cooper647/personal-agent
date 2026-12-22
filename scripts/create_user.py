"""Create a team member and print the API key once.

Usage:
    python scripts/create_user.py --name "张三" --role member --quota 50000
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.models import User
from app.services.users import create_user
from sqlalchemy import func, select


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an Agent team user")
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=["admin", "member"], default="member")
    parser.add_argument(
        "--quota",
        type=int,
        default=0,
        help="daily token quota; 0 means unlimited",
    )
    args = parser.parse_args()
    init_db()
    with SessionLocal() as db:
        has_users = bool(db.scalar(select(func.count(User.id))) or 0)
    role = args.role
    if not has_users and not get_settings().api_token:
        role = "admin"
        if args.role != "admin":
            print("没有已存在的成员且未设置 AGENT_API_TOKEN，第一个成员设为管理员。")
    user, api_key = create_user(
        name=args.name, role=role, daily_token_quota=args.quota
    )
    print(f"user_id: {user.id}")
    print(f"name:    {user.name}")
    print(f"role:    {user.role}")
    print(f"quota:   {user.daily_token_quota}")
    print(f"api_key: {api_key}")
    print("请立即保存 api_key；服务端只保存哈希，之后无法再次查看。")


if __name__ == "__main__":
    main()

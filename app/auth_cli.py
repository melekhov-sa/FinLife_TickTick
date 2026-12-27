"""Команды входа для сервера.

  python -m app.auth_cli set-password --email E [--create]
      пароль — из переменной NEW_PASSWORD, скрытым вводом в терминале или
      первой строкой stdin
  python -m app.auth_cli reset-link [--email E]
      разовая ссылка «новый пароль» (30 минут) — в Telegram и на экран

На сервере ссылку присылает ./reset_password_link.sh.
"""
import argparse
import getpass
import os
import sys

from sqlalchemy import func

from app.application.auth.notices import security_notice
from app.application.auth.passwords import MIN_LENGTH, hash_password
from app.application.auth.reset import TTL, create_reset_token
from app.config import get_settings
from app.infrastructure.db.models import User


def _default_session_factory():
    from app.infrastructure.db.session import get_session_factory
    return get_session_factory()()


def _set_password(db, email: str, create: bool, stdin, out) -> int:
    password = os.environ.get("NEW_PASSWORD")
    if not password:
        # В терминале — скрытый ввод с подсказкой, иначе первая строка stdin.
        password = (getpass.getpass("Новый пароль: ") if stdin.isatty()
                    else stdin.readline().rstrip("\r\n"))
    if len(password) < MIN_LENGTH:
        print(f"Пароль — не короче {MIN_LENGTH} символов", file=out)
        return 2
    user = db.query(User).filter(func.lower(User.email) == email).first()
    if user is None:
        if not create:
            print(f"Нет пользователя {email} (добавьте --create)", file=out)
            return 1
        user = User(email=email)
        db.add(user)
    user.password_hash = hash_password(password)
    db.commit()
    print(f"Пароль задан: {email}", file=out)
    return 0


def _reset_link(db, email: str | None, out) -> int:
    if email:
        user = db.query(User).filter(func.lower(User.email) == email).first()
    else:
        admins = db.query(User).filter(User.is_admin.is_(True)).order_by(User.id).all()
        if len(admins) > 1:
            print("Админов несколько — укажите --email", file=out)
            return 1
        user = admins[0] if admins else None
    if user is None:
        print("Пользователь не найден", file=out)
        return 1
    token = create_reset_token(db, user.id)
    db.commit()
    link = f"{get_settings().APP_URL.rstrip('/')}/reset-password#t={token}"
    minutes = int(TTL.total_seconds() // 60)
    send = security_notice(db, user.id,
                           f"Ссылка для нового пароля Centricore ({minutes} минут, один раз): {link}")
    if send is not None:
        send()
        print("Отправлено в Telegram", file=out)
    else:
        print("Telegram не привязан — откройте ссылку отсюда", file=out)
    print(link, file=out)
    return 0


def main(argv=None, session_factory=None, stdin=None, out=None) -> int:
    out = out or sys.stdout
    parser = argparse.ArgumentParser(prog="python -m app.auth_cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("set-password", help="задать пароль (NEW_PASSWORD или stdin)")
    sp.add_argument("--email", required=True)
    sp.add_argument("--create", action="store_true", help="завести пользователя, если его нет")
    rl = sub.add_parser("reset-link", help="разовая ссылка «новый пароль» в Telegram")
    rl.add_argument("--email")
    args = parser.parse_args(argv)
    db = (session_factory or _default_session_factory)()
    try:
        if args.cmd == "set-password":
            return _set_password(db, args.email.strip().lower(), args.create, stdin or sys.stdin, out)
        return _reset_link(db, args.email.strip().lower() if args.email else None, out)
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())

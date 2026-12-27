"""Пароли: argon2id (argon2-cffi, параметры библиотеки по умолчанию)."""
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_LENGTH = 8

_ph = PasswordHasher()
# Для входа в несуществующую учётку: проверка занимает то же время, что и
# настоящая, — по задержке ответа не узнать, какие почты есть в базе.
_DUMMY_HASH = _ph.hash("timing-equalizer-not-a-password")


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(stored: str | None, password: str) -> bool:
    try:
        if not stored:
            _ph.verify(_DUMMY_HASH, password)
            return False
        return _ph.verify(stored, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(stored: str) -> bool:
    return _ph.check_needs_rehash(stored)

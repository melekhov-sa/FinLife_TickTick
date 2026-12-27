"""Пароли своего входа: argon2id, без открытого текста, кривой отпечаток не пускает."""
from app.application.auth import passwords


def test_hash_verifies_and_is_not_plaintext():
    h = passwords.hash_password("correct horse 1")
    assert h.startswith("$argon2id$") and "correct" not in h
    assert passwords.verify_password(h, "correct horse 1")
    assert not passwords.verify_password(h, "wrong")


def test_missing_or_broken_hash_never_matches():
    assert not passwords.verify_password(None, "anything")
    assert not passwords.verify_password("", "anything")
    assert not passwords.verify_password("not-a-hash", "anything")


def test_fresh_hash_needs_no_rehash():
    assert not passwords.needs_rehash(passwords.hash_password("x" * 8))

"""Совместимость с хэшами, которые уже лежат в базе.

Хэши ниже сгенерированы через auth.password.hash_password, когда он работал на passlib
(CryptContext(schemes=["bcrypt"]), ident $2b$, 12 раундов, truncate_error=False).
После замены passlib старые пароли обязаны проверяться — иначе никто не войдёт.
Хэши захардкожены, чтобы тесты работали и без установленного passlib.
"""

from auth.password import verify_password

KNOWN_PASSWORD = "Correct-Horse-42"
KNOWN_HASH = "$2b$12$nJIm86uADUp8au.POHcqEe6YiRXlFKx0QkyAnmDmhihuoM3JIz0wq"

# 100 символов, 199 байт в UTF-8. bcrypt учитывает только первые 72 байта, и passlib
# молча обрезал пароль до них. Граница 72 байт приходится на середину буквы «ж»
# (1 байт «a» + 35 букв по 2 байта = 71), поэтому тест проверяет и обрезку по байтам,
# а не по символам.
LONG_PASSWORD = "a" + "ж" * 99
LONG_HASH = "$2b$12$MPEQ7B0d9wpoSEXB36NT4ee1U8mBhO/7VEBNAuyVl0WLrJOaP0LQO"


def test_long_password_fixture_is_longer_than_72_bytes():
    assert len(LONG_PASSWORD.encode("utf-8")) == 199


def test_passlib_hash_accepts_correct_password_and_rejects_wrong():
    assert verify_password(KNOWN_PASSWORD, KNOWN_HASH)
    assert not verify_password("Correct-Horse-43", KNOWN_HASH)
    assert not verify_password("", KNOWN_HASH)


def test_passlib_hash_of_long_password_accepts_same_long_password():
    assert verify_password(LONG_PASSWORD, LONG_HASH)


def test_invalid_hash_returns_false():
    # Мусор в hashed_password не должен ронять /login с 500.
    for bad_hash in ["", "not-a-hash", "$2b$12$short", KNOWN_PASSWORD]:
        assert verify_password(KNOWN_PASSWORD, bad_hash) is False, bad_hash

import bcrypt

# bcrypt учитывает только первые 72 байта пароля.
BCRYPT_MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    # Длиннее 72 байт новые пароли не принимает схема регистрации (UserCreate),
    # а сам bcrypt на такой пароль выбрасывает ValueError.
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Старые хэши делал passlib: он молча обрезал пароль до 72 байт UTF-8.
    # Обрезаем так же, иначе длинные старые пароли перестанут подходить.
    password = plain_password.encode("utf-8")[:BCRYPT_MAX_PASSWORD_BYTES]
    try:
        return bcrypt.checkpw(password, hashed_password.encode("utf-8"))
    except ValueError:
        # Строка в hashed_password не является bcrypt-хэшем.
        return False

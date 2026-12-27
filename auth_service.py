from repositories import get_user_by_username
from security import verify_password, create_access_token


def authenticate_user(
    username: str,
    password: str
) -> str | None:

    user = get_user_by_username(username)

    if user is None:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return create_access_token(user.id)
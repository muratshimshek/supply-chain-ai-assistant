from datetime import datetime, timedelta, timezone

import jwt

from config import JWT_SECRET_KEY, JWT_ALGORITHM
from security import create_access_token, decode_access_token


def test_jwt():
    token = create_access_token(1)

    # Valid token
    assert decode_access_token(token) == 1
    print("PASSED: Valid token")

    # Invalid token
    assert decode_access_token("invalid-token") is None
    print("PASSED: Invalid token")

    # Tampered signature
    header, payload, signature = token.split(".")

    first_char = "A" if signature[0] != "A" else "B"
    modified_signature = first_char + signature[1:]

    tampered_token = f"{header}.{payload}.{modified_signature}"

    assert decode_access_token(tampered_token) is None
    print("PASSED: Tampered token")

    # Expired token
    now = datetime.now(timezone.utc)

    expired_token = jwt.encode(
        {
            "sub": "1",
            "iat": now - timedelta(minutes=60),
            "exp": now - timedelta(minutes=30),
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

    assert decode_access_token(expired_token) is None
    print("PASSED: Expired token")

    print("All JWT tests passed.")


if __name__ == "__main__":
    test_jwt()
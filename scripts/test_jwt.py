from datetime import datetime, timedelta, timezone
import base64
import json
import secrets
import jwt

from backend.auth.security import (
    create_access_token,
    decode_access_token,
    get_jwt_secret,
    JWT_ALGORITHM,
    JWT_ISSUER,
    JWT_AUDIENCE,
)


def expect_rejection(name, token, expected_error):
    try:
        decode_access_token(token)
    except expected_error:
        print(f"[PASS] {name}")
    else:
        raise AssertionError(f"[FAIL] {name}")


def main():
    now = datetime.now(timezone.utc)

    payload = {
        "sub": "1",
        "iat": now,
        "exp": now + timedelta(minutes=30),
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
    }

    secret = get_jwt_secret()

    def sign(data, key=secret):
        return jwt.encode(
            data, key, algorithm=JWT_ALGORITHM
        )

    # JWT-001: Token valido
    token = create_access_token(1)
    assert decode_access_token(token)["sub"] == "1"
    print("[PASS] JWT-001: Token valido")

    # JWT-002: Payload manipulado
    header, body, signature = token.split(".")

    modified = decode_access_token(token)
    modified["sub"] = "999999"

    new_body = base64.urlsafe_b64encode(
        json.dumps(modified).encode()
    ).decode().rstrip("=")

    tampered = f"{header}.{new_body}.{signature}"

    expect_rejection(
        "JWT-002: Token manipulado",
        tampered,
        jwt.InvalidSignatureError,
    )

    # JWT-003: Token expirado
    expired = {
        **payload,
        "iat": now - timedelta(hours=1),
        "exp": now - timedelta(minutes=1),
    }

    expect_rejection(
        "JWT-003: Token expirado",
        sign(expired),
        jwt.ExpiredSignatureError,
    )

    # JWT-004: Firma incorrecta
    expect_rejection(
        "JWT-004: Firma incorrecta",
        sign(payload, secrets.token_hex(32)),
        jwt.InvalidSignatureError,
    )

    # JWT-005: Audiencia incorrecta
    expect_rejection(
        "JWT-005: Audiencia incorrecta",
        sign({**payload, "aud": "otra-aplicacion"}),
        jwt.InvalidAudienceError,
    )

    # JWT-006: Emisor incorrecto
    expect_rejection(
        "JWT-006: Emisor incorrecto",
        sign({**payload, "iss": "otro-servidor"}),
        jwt.InvalidIssuerError,
    )

    # JWT-007: Claim obligatorio ausente
    incomplete = payload.copy()
    del incomplete["exp"]

    expect_rejection(
        "JWT-007: Expiracion ausente",
        sign(incomplete),
        jwt.MissingRequiredClaimError,
    )

    print("\n7 de 7 pruebas superadas")


if __name__ == "__main__":
    main()


from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
import importlib

import pytest

from jose import jwt as jose_jwt

from app.exceptions.security_exceptions import (
    TokenInvalidoError,
)


jwt_module = importlib.import_module(
    "app.security.jwt"
)


# ==========================================
# CONSTANTES DE PRUEBA
# ==========================================

TEST_SECRET = (
    "pytest-jwt-security-secret-"
    "only-for-automated-testing-123456789"
)

WRONG_SECRET = (
    "pytest-different-secret-"
    "invalid-signature-987654321"
)

TEST_ALGORITHM = "HS256"

TEST_EXPIRE_MINUTES = 15

EXPECTED_CLAIMS = {
    "sub",
    "user_id",
    "rol",
    "sid",
    "jti",
    "iat",
    "exp",
    "type",
}


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture(autouse=True)
def configure_test_jwt(monkeypatch):

    monkeypatch.setattr(
        jwt_module,
        "JWT_SECRET_KEY",
        TEST_SECRET,
    )

    monkeypatch.setattr(
        jwt_module,
        "JWT_ALGORITHM",
        TEST_ALGORITHM,
    )

    monkeypatch.setattr(
        jwt_module,
        "JWT_EXPIRE_MINUTES",
        TEST_EXPIRE_MINUTES,
    )


@pytest.fixture
def user_data():

    return {
        "sub": "pytest_usuario",
        "user_id": 100,
        "rol": "operador",
    }


@pytest.fixture
def session_id():

    return uuid4()


@pytest.fixture
def session_expires_at():

    return datetime.now(
        timezone.utc
    ) + timedelta(hours=2)


@pytest.fixture
def valid_payload():

    now = int(
        datetime.now(
            timezone.utc
        ).timestamp()
    )

    return {
        "sub": "pytest_usuario",
        "user_id": 100,
        "rol": "operador",
        "sid": str(uuid4()),
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + 900,
        "type": "access",
    }


# ==========================================
# HELPERS
# ==========================================

def sign_token(
    payload,
    secret=TEST_SECRET,
    algorithm=TEST_ALGORITHM,
):

    return jose_jwt.encode(
        payload,
        secret,
        algorithm=algorithm,
    )


def verify_invalid_token(token):

    with pytest.raises(
        TokenInvalidoError
    ) as error:

        jwt_module.decode_access_token(
            token
        )

    assert error.value.status_code == 401

    assert error.value.code == (
        "invalid_token"
    )


# ==========================================
# 1. GENERACIÓN DE ACCESS TOKENS
# ==========================================

def test_create_access_token(
    user_data,
    session_id,
    session_expires_at,
):

    token = jwt_module.create_access_token(
        data=user_data,
        session_id=session_id,
        session_expires_at=session_expires_at,
    )

    assert isinstance(token, str)

    assert token

    assert len(token.split(".")) == 3

    assert len(token) <= (
        jwt_module.MAX_ACCESS_TOKEN_LENGTH
    )


def test_created_token_can_be_decoded(
    user_data,
    session_id,
    session_expires_at,
):

    token = jwt_module.create_access_token(
        user_data,
        session_id,
        session_expires_at,
    )

    payload = jwt_module.decode_access_token(
        token
    )

    assert payload["sub"] == user_data["sub"]

    assert payload["user_id"] == (
        user_data["user_id"]
    )

    assert payload["rol"] == user_data["rol"]

    assert payload["sid"] == str(session_id)

    assert payload["type"] == "access"

    assert isinstance(
        UUID(payload["jti"]),
        UUID,
    )


def test_token_contains_only_expected_claims(
    user_data,
    session_id,
    session_expires_at,
):

    token = jwt_module.create_access_token(
        user_data,
        session_id,
        session_expires_at,
    )

    payload = jwt_module.decode_access_token(
        token
    )

    assert set(payload) == EXPECTED_CLAIMS


def test_sensitive_additional_claims_are_excluded(
    user_data,
    session_id,
    session_expires_at,
):

    user_data.update({
        "password": "pytest_password",
        "password_hash": "pytest_hash",
        "refresh_token": "pytest_refresh",
        "email": "pytest@example.com",
    })

    token = jwt_module.create_access_token(
        user_data,
        session_id,
        session_expires_at,
    )

    payload = jwt_module.decode_access_token(
        token
    )

    assert set(payload) == EXPECTED_CLAIMS

    assert "password" not in payload

    assert "password_hash" not in payload

    assert "refresh_token" not in payload

    assert "email" not in payload


def test_reserved_claims_cannot_be_overridden(
    user_data,
    session_id,
    session_expires_at,
):

    user_data.update({
        "sid": str(uuid4()),
        "jti": str(uuid4()),
        "iat": 1,
        "exp": 9999999999,
        "type": "refresh",
    })

    token = jwt_module.create_access_token(
        user_data,
        session_id,
        session_expires_at,
    )

    payload = jwt_module.decode_access_token(
        token
    )

    assert payload["sid"] == str(session_id)

    assert payload["jti"] != user_data["jti"]

    assert payload["iat"] != user_data["iat"]

    assert payload["exp"] != user_data["exp"]

    assert payload["type"] == "access"


def test_token_creation_does_not_modify_input(
    user_data,
    session_id,
    session_expires_at,
):

    original_data = user_data.copy()

    jwt_module.create_access_token(
        user_data,
        session_id,
        session_expires_at,
    )

    assert user_data == original_data


def test_access_tokens_have_unique_jti(
    user_data,
    session_id,
    session_expires_at,
):

    tokens = [
        jwt_module.create_access_token(
            user_data,
            session_id,
            session_expires_at,
        )
        for _ in range(20)
    ]

    payloads = [
        jwt_module.decode_access_token(token)
        for token in tokens
    ]

    token_ids = {
        payload["jti"]
        for payload in payloads
    }

    assert len(token_ids) == 20

    assert len(set(tokens)) == 20


def test_tokens_preserve_session_id(
    user_data,
    session_id,
    session_expires_at,
):

    for _ in range(5):

        token = jwt_module.create_access_token(
            user_data,
            session_id,
            session_expires_at,
        )

        payload = jwt_module.decode_access_token(
            token
        )

        assert payload["sid"] == str(
            session_id
        )


# ==========================================
# 2. FIRMA CRIPTOGRÁFICA
# ==========================================

def test_valid_signature_is_accepted(
    valid_payload,
):

    token = sign_token(valid_payload)

    payload = jwt_module.decode_access_token(
        token
    )

    assert payload == valid_payload


def test_wrong_signature_is_rejected(
    valid_payload,
):

    token = sign_token(
        valid_payload,
        secret=WRONG_SECRET,
    )

    verify_invalid_token(token)


def test_modified_signature_is_rejected(
    valid_payload,
):

    token = sign_token(valid_payload)

    header, payload, signature = token.split(".")

    replacement = (
        "A" if signature[0] != "A" else "B"
    )

    modified_signature = (
        replacement + signature[1:]
    )

    modified_token = (
        f"{header}.{payload}.{modified_signature}"
    )

    verify_invalid_token(modified_token)


def test_modified_payload_is_rejected(
    valid_payload,
):

    original_token = sign_token(
        valid_payload
    )

    modified_payload = valid_payload.copy()

    modified_payload["rol"] = "admin"

    modified_token = sign_token(
        modified_payload
    )

    header, _, original_signature = (
        original_token.split(".")
    )

    _, new_payload, _ = (
        modified_token.split(".")
    )

    tampered_token = (
        f"{header}.{new_payload}."
        f"{original_signature}"
    )

    verify_invalid_token(tampered_token)


def test_modified_header_is_rejected(
    valid_payload,
):

    token = sign_token(valid_payload)

    _, payload, signature = token.split(".")

    # {"alg":"none","typ":"JWT"}
    modified_header = (
        "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0"
    )

    modified_token = (
        f"{modified_header}.{payload}.{signature}"
    )

    verify_invalid_token(modified_token)


# ==========================================
# 3. ALGORITMOS NO AUTORIZADOS
# ==========================================

@pytest.mark.parametrize(
    "algorithm",
    [
        "HS384",
        "HS512",
    ],
)
def test_unapproved_algorithm_is_rejected(
    valid_payload,
    algorithm,
):

    token = sign_token(
        valid_payload,
        algorithm=algorithm,
    )

    verify_invalid_token(token)


def test_unsigned_token_is_rejected(
    valid_payload,
):

    token = sign_token(valid_payload)

    _, payload, _ = token.split(".")

    header = (
        "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0"
    )

    unsigned_token = (
        f"{header}.{payload}."
    )

    verify_invalid_token(unsigned_token)


# ==========================================
# 4. CLAIMS OBLIGATORIOS
# ==========================================

@pytest.mark.parametrize(
    "claim",
    [
        "sub",
        "user_id",
        "rol",
        "sid",
        "jti",
        "iat",
        "exp",
        "type",
    ],
)
def test_missing_required_claim_is_rejected(
    valid_payload,
    claim,
):

    valid_payload.pop(claim)

    token = sign_token(valid_payload)

    verify_invalid_token(token)


# ==========================================
# 5. VALIDACIÓN DE SUBJECT
# ==========================================

@pytest.mark.parametrize(
    "subject",
    [
        None,
        "",
        "   ",
        123,
        True,
        [],
        {},
        "a" * 101,
    ],
)
def test_invalid_subject_is_rejected(
    valid_payload,
    subject,
):

    valid_payload["sub"] = subject

    token = sign_token(valid_payload)

    verify_invalid_token(token)


def test_maximum_subject_length_is_accepted(
    valid_payload,
):

    valid_payload["sub"] = "a" * 100

    token = sign_token(valid_payload)

    payload = jwt_module.decode_access_token(
        token
    )

    assert len(payload["sub"]) == 100


# ==========================================
# 6. VALIDACIÓN DE USER_ID
# ==========================================

@pytest.mark.parametrize(
    "user_id",
    [
        None,
        0,
        -1,
        "100",
        1.5,
        True,
        False,
        [],
        {},
    ],
)
def test_invalid_user_id_is_rejected(
    valid_payload,
    user_id,
):

    valid_payload["user_id"] = user_id

    token = sign_token(valid_payload)

    verify_invalid_token(token)


# ==========================================
# 7. VALIDACIÓN DE ROLES
# ==========================================

@pytest.mark.parametrize(
    "role",
    [
        "admin",
        "operador",
        "consulta",
    ],
)
def test_valid_role_is_accepted(
    valid_payload,
    role,
):

    valid_payload["rol"] = role

    token = sign_token(valid_payload)

    payload = jwt_module.decode_access_token(
        token
    )

    assert payload["rol"] == role


@pytest.mark.parametrize(
    "role",
    [
        None,
        "",
        " ",
        "superadmin",
        "ADMIN",
        "operador ",
        "invitado",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_role_is_rejected(
    valid_payload,
    role,
):

    valid_payload["rol"] = role

    token = sign_token(valid_payload)

    verify_invalid_token(token)


# ==========================================
# 8. VALIDACIÓN DEL TIPO DE TOKEN
# ==========================================

@pytest.mark.parametrize(
    "token_type",
    [
        None,
        "",
        "refresh",
        "bearer",
        "ACCESS",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_token_type_is_rejected(
    valid_payload,
    token_type,
):

    valid_payload["type"] = token_type

    token = sign_token(valid_payload)

    verify_invalid_token(token)


# ==========================================
# 9. VALIDACIÓN DE UUID
# ==========================================

@pytest.mark.parametrize(
    "claim",
    [
        "sid",
        "jti",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "invalid-uuid",
        "123456",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_uuid_claim_is_rejected(
    valid_payload,
    claim,
    value,
):

    valid_payload[claim] = value

    token = sign_token(valid_payload)

    verify_invalid_token(token)


# ==========================================
# 10. VALIDACIÓN TEMPORAL
# ==========================================

def test_expired_token_is_rejected(
    valid_payload,
):

    now = int(
        datetime.now(timezone.utc).timestamp()
    )

    valid_payload["iat"] = now - 600

    valid_payload["exp"] = now - 60

    token = sign_token(valid_payload)

    verify_invalid_token(token)


def test_token_expiring_now_is_rejected(
    valid_payload,
):

    now = int(
        datetime.now(timezone.utc).timestamp()
    )

    valid_payload["iat"] = now - 60

    valid_payload["exp"] = now

    token = sign_token(valid_payload)

    verify_invalid_token(token)


def test_future_issued_at_is_rejected(
    valid_payload,
):

    now = int(
        datetime.now(timezone.utc).timestamp()
    )

    valid_payload["iat"] = now + 60

    valid_payload["exp"] = now + 900

    token = sign_token(valid_payload)

    verify_invalid_token(token)


def test_expiration_before_issued_at_is_rejected(
    valid_payload,
):

    now = int(
        datetime.now(timezone.utc).timestamp()
    )

    valid_payload["iat"] = now

    valid_payload["exp"] = now - 1

    token = sign_token(valid_payload)

    verify_invalid_token(token)


def test_expiration_equal_to_issued_at_is_rejected(
    valid_payload,
):

    now = int(
        datetime.now(timezone.utc).timestamp()
    )

    valid_payload["iat"] = now

    valid_payload["exp"] = now

    token = sign_token(valid_payload)

    verify_invalid_token(token)


@pytest.mark.parametrize(
    "issued_at",
    [
        0,
        -1,
    ],
)
def test_non_positive_issued_at_is_rejected(
    valid_payload,
    issued_at,
):

    valid_payload["iat"] = issued_at

    token = sign_token(valid_payload)

    verify_invalid_token(token)


@pytest.mark.parametrize(
    "claim",
    [
        "iat",
        "exp",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "invalid",
        "9999999999",
        123.45,
        True,
        False,
        [],
        {},
        float("inf"),
    ],
)
def test_invalid_timestamp_type_is_rejected(
    valid_payload,
    claim,
    value,
):

    valid_payload[claim] = value

    token = sign_token(valid_payload)

    verify_invalid_token(token)


# ==========================================
# 11. EXPIRACIÓN LIMITADA POR LA SESIÓN
# ==========================================

def test_token_respects_configured_duration(
    user_data,
    session_id,
    session_expires_at,
):

    token = jwt_module.create_access_token(
        user_data,
        session_id,
        session_expires_at,
    )

    payload = jwt_module.decode_access_token(
        token
    )

    assert (
        payload["exp"] - payload["iat"]
    ) == TEST_EXPIRE_MINUTES * 60


def test_token_cannot_outlive_session(
    user_data,
    session_id,
):

    expiration = datetime.now(
        timezone.utc
    ) + timedelta(minutes=2)

    token = jwt_module.create_access_token(
        user_data,
        session_id,
        expiration,
    )

    payload = jwt_module.decode_access_token(
        token
    )

    assert payload["exp"] == int(
        expiration.timestamp()
    )


def test_expired_session_cannot_generate_token(
    user_data,
    session_id,
):

    expiration = datetime.now(
        timezone.utc
    ) - timedelta(minutes=1)

    with pytest.raises(TokenInvalidoError):

        jwt_module.create_access_token(
            user_data,
            session_id,
            expiration,
        )


def test_naive_session_expiration_is_rejected(
    user_data,
    session_id,
):

    expiration = datetime.now() + timedelta(
        minutes=5
    )

    with pytest.raises(ValueError):

        jwt_module.create_access_token(
            user_data,
            session_id,
            expiration,
        )


def test_invalid_session_id_cannot_generate_token(
    user_data,
    session_expires_at,
):

    with pytest.raises(ValueError):

        jwt_module.create_access_token(
            user_data,
            "invalid-session-id",
            session_expires_at,
        )


# ==========================================
# 12. TOKENS MALFORMADOS
# ==========================================

@pytest.mark.parametrize(
    "token",
    [
        None,
        "",
        " ",
        "invalid-token",
        "header.payload",
        "header.payload.signature.extra",
        ".payload.signature",
        "header..signature",
        "header.payload.",
        "a.b.c",
        "...",
        "🔥.🔥.🔥",
        123,
        True,
        [],
        {},
        b"header.payload.signature",
    ],
)
def test_malformed_token_is_rejected(
    token,
):

    verify_invalid_token(token)


def test_oversized_token_is_rejected():

    token = "a" * (
        jwt_module.MAX_ACCESS_TOKEN_LENGTH + 1
    )

    verify_invalid_token(token)


def test_oversized_structured_token_is_rejected():

    token = (
        "header."
        + "a" * jwt_module.MAX_ACCESS_TOKEN_LENGTH
        + ".signature"
    )

    verify_invalid_token(token)


def test_oversized_signed_token_is_rejected(
    valid_payload,
):

    valid_payload["extra"] = (
        "a" * jwt_module.MAX_ACCESS_TOKEN_LENGTH
    )

    token = sign_token(valid_payload)

    assert len(token) > (
        jwt_module.MAX_ACCESS_TOKEN_LENGTH
    )

    verify_invalid_token(token)


# ==========================================
# 13. VALIDACIÓN ANTES DE FIRMAR
# ==========================================

@pytest.mark.parametrize(
    "claim",
    [
        "sub",
        "user_id",
        "rol",
    ],
)
def test_missing_user_data_prevents_token_creation(
    user_data,
    session_id,
    session_expires_at,
    claim,
):

    user_data.pop(claim)

    with pytest.raises(TokenInvalidoError):

        jwt_module.create_access_token(
            user_data,
            session_id,
            session_expires_at,
        )


@pytest.mark.parametrize(
    "claim,value",
    [
        ("sub", ""),
        ("sub", "a" * 101),
        ("user_id", 0),
        ("user_id", True),
        ("user_id", "100"),
        ("rol", "superadmin"),
        ("rol", None),
    ],
)
def test_invalid_user_data_prevents_token_creation(
    user_data,
    session_id,
    session_expires_at,
    claim,
    value,
):

    user_data[claim] = value

    with pytest.raises(TokenInvalidoError):

        jwt_module.create_access_token(
            user_data,
            session_id,
            session_expires_at,
        )


# ==========================================
# 14. VALIDACIÓN DIRECTA DE CLAIMS
# ==========================================

@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        "",
        123,
        True,
    ],
)
def test_non_dictionary_payload_is_rejected(
    payload,
):

    with pytest.raises(TokenInvalidoError):

        jwt_module.validate_access_token_claims(
            payload
        )


def test_valid_payload_passes_direct_validation(
    valid_payload,
):

    assert (
        jwt_module.validate_access_token_claims(
            valid_payload
        )
        is None
    )

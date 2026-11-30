
import importlib

from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from argon2 import Type, extract_parameters

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.security.password import (
    hash_password,
    verify_password,
)


password_module = importlib.import_module(
    "app.security.password"
)


# ==========================================
# CONSTANTES
# ==========================================

PASSWORD = "PytestSecurity123!"

OTHER_PASSWORD = "PytestSecurity456!"

SECRET_VALUE = "PYTEST_SENSITIVE_PASSWORD"


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture(scope="module")
def hash_valido():

    return hash_password(PASSWORD)


# ==========================================
# 1. GENERACIÓN DE HASHES
# ==========================================

def test_hash_password_returns_string():

    resultado = hash_password(PASSWORD)

    assert isinstance(resultado, str)

    assert resultado


def test_hash_password_uses_argon2id():

    resultado = hash_password(PASSWORD)

    assert resultado.startswith("$argon2id$")


def test_hash_does_not_contain_plain_password():

    resultado = hash_password(PASSWORD)

    assert PASSWORD not in resultado

    assert resultado != PASSWORD


def test_hash_password_generates_unique_hashes():

    hashes = {
        hash_password(PASSWORD)
        for _ in range(5)
    }

    assert len(hashes) == 5

    for resultado in hashes:

        assert verify_password(
            PASSWORD,
            resultado,
        )


# ==========================================
# 2. PARÁMETROS CRIPTOGRÁFICOS
# ==========================================

@pytest.mark.parametrize(
    "parametro,valor_esperado",
    [
        ("type", Type.ID),
        ("version", 19),
        ("memory_cost", 65536),
        ("time_cost", 3),
        ("parallelism", 4),
        ("salt_len", 16),
        ("hash_len", 32),
    ],
)
def test_argon2_parameters(
    hash_valido,
    parametro,
    valor_esperado,
):

    parametros = extract_parameters(
        hash_valido
    )

    assert getattr(
        parametros,
        parametro,
    ) == valor_esperado


def test_argon2_salts_are_unique():

    salts = set()

    for _ in range(5):

        resultado = hash_password(
            PASSWORD
        )

        salt = resultado.split("$")[4]

        salts.add(salt)

    assert len(salts) == 5


# ==========================================
# 3. VERIFICACIÓN DE CONTRASEÑAS
# ==========================================

def test_verify_correct_password(
    hash_valido,
):

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is True


def test_verify_incorrect_password(
    hash_valido,
):

    assert verify_password(
        OTHER_PASSWORD,
        hash_valido,
    ) is False


def test_verify_password_is_case_sensitive(
    hash_valido,
):

    assert verify_password(
        PASSWORD.lower(),
        hash_valido,
    ) is False


def test_verify_password_does_not_trim_spaces(
    hash_valido,
):

    assert verify_password(
        f" {PASSWORD}",
        hash_valido,
    ) is False

    assert verify_password(
        f"{PASSWORD} ",
        hash_valido,
    ) is False


def test_verify_password_does_not_accept_hash_as_password(
    hash_valido,
):

    assert verify_password(
        hash_valido,
        hash_valido,
    ) is False


def test_verify_password_against_another_hash(
    hash_valido,
):

    otro_hash = hash_password(
        OTHER_PASSWORD
    )

    assert verify_password(
        PASSWORD,
        otro_hash,
    ) is False

    assert verify_password(
        OTHER_PASSWORD,
        hash_valido,
    ) is False


# ==========================================
# 4. LONGITUDES VÁLIDAS
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        8,
        9,
        15,
        32,
        64,
        72,
        73,
        100,
        127,
        128,
    ],
)
def test_valid_password_lengths(
    longitud,
):

    password = "A" * longitud

    resultado = hash_password(
        password
    )

    assert verify_password(
        password,
        resultado,
    ) is True


# ==========================================
# 5. LONGITUDES INVÁLIDAS
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        0,
        1,
        7,
        129,
        256,
        1024,
        10000,
    ],
)
def test_hash_rejects_invalid_password_lengths(
    longitud,
):

    password = "A" * longitud

    with pytest.raises(
        ValueError
    ):

        hash_password(password)


@pytest.mark.parametrize(
    "longitud",
    [
        0,
        1,
        7,
        129,
        256,
        1024,
        10000,
    ],
)
def test_verify_rejects_invalid_password_lengths(
    hash_valido,
    longitud,
):

    password = "A" * longitud

    assert verify_password(
        password,
        hash_valido,
    ) is False


# ==========================================
# 6. TIPOS DE DATOS INVÁLIDOS
# ==========================================

@pytest.mark.parametrize(
    "password",
    [
        None,
        12345678,
        12.345678,
        True,
        False,
        b"Password123!",
        [],
        {},
        (),
    ],
)
def test_hash_rejects_invalid_password_types(
    password,
):

    with pytest.raises(
        ValueError
    ):

        hash_password(password)


@pytest.mark.parametrize(
    "password",
    [
        None,
        12345678,
        12.345678,
        True,
        False,
        b"Password123!",
        [],
        {},
        (),
    ],
)
def test_verify_rejects_invalid_password_types(
    hash_valido,
    password,
):

    assert verify_password(
        password,
        hash_valido,
    ) is False


# ==========================================
# 7. UNICODE Y CARACTERES ESPECIALES
# ==========================================

@pytest.mark.parametrize(
    "password",
    [
        "ContraseñaSegura123!",
        "ContraseñaÁÉÍÓÚ",
        "日本語のパスワード123",
        "ПарольБезопасности123",
        "密码安全测试12345678",
        "Password🔐123!",
        "🔐" * 128,
        "ñ" * 128,
        "á" * 128,
        "A!@#$%^&*()_+-=",
        " Password123! ",
        "Password con espacios",
        "Password\t123!",
        "Password\n123!",
        "Password\x00123!",
        " " * 8,
    ],
)
def test_unicode_and_special_characters(
    password,
):

    resultado = hash_password(
        password
    )

    assert verify_password(
        password,
        resultado,
    ) is True


def test_unicode_password_is_not_normalized():

    password_compuesta = (
        "Contrase\u00f1a123!"
    )

    password_descompuesta = (
        "Contrasen\u0303a123!"
    )

    assert (
        password_compuesta
        != password_descompuesta
    )

    resultado = hash_password(
        password_compuesta
    )

    assert verify_password(
        password_compuesta,
        resultado,
    ) is True

    assert verify_password(
        password_descompuesta,
        resultado,
    ) is False


@pytest.mark.parametrize(
    "password",
    [
        "Password123\ud800",
        "Password123\udfff",
        "\ud800" * 8,
    ],
)
def test_hash_rejects_invalid_unicode(
    password,
):

    with pytest.raises(
        ValueError
    ):

        hash_password(password)


@pytest.mark.parametrize(
    "password",
    [
        "Password123\ud800",
        "Password123\udfff",
        "\ud800" * 8,
    ],
)
def test_verify_rejects_invalid_unicode(
    hash_valido,
    password,
):

    assert verify_password(
        password,
        hash_valido,
    ) is False


# ==========================================
# 8. PROTECCIÓN CONTRA TRUNCAMIENTO
# ==========================================

@pytest.mark.parametrize(
    "longitud_prefijo",
    [
        71,
        72,
        73,
        100,
        127,
    ],
)
def test_password_is_not_truncated(
    longitud_prefijo,
):

    prefijo = "A" * longitud_prefijo

    password_original = prefijo + "X"

    password_diferente = prefijo + "Y"

    resultado = hash_password(
        password_original
    )

    assert verify_password(
        password_original,
        resultado,
    ) is True

    assert verify_password(
        password_diferente,
        resultado,
    ) is False


def test_multibyte_password_is_not_truncated():

    prefijo = "🔐" * 100

    password_original = prefijo + "X"

    password_diferente = prefijo + "Y"

    resultado = hash_password(
        password_original
    )

    assert verify_password(
        password_original,
        resultado,
    ) is True

    assert verify_password(
        password_diferente,
        resultado,
    ) is False


def test_password_with_null_byte_is_not_truncated():

    password_original = (
        "Password123\x00ABC"
    )

    password_diferente = (
        "Password123\x00XYZ"
    )

    resultado = hash_password(
        password_original
    )

    assert verify_password(
        password_original,
        resultado,
    ) is True

    assert verify_password(
        password_diferente,
        resultado,
    ) is False


# ==========================================
# 9. HASHES CON TIPOS INVÁLIDOS
# ==========================================

@pytest.mark.parametrize(
    "hash_invalido",
    [
        None,
        12345678,
        True,
        False,
        b"invalid_hash",
        [],
        {},
        (),
        "",
    ],
)
def test_verify_rejects_invalid_hash_types(
    hash_invalido,
):

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False


# ==========================================
# 10. ALGORITMOS DESCONOCIDOS
# ==========================================

@pytest.mark.parametrize(
    "hash_invalido",
    [
        "texto_plano",
        "invalid_hash",
        "$2a$invalid",
        "$2b$invalid",
        "$2y$invalid",
        "$argon2i$invalid",
        "$argon2d$invalid",
        "$sha256$invalid",
        "$sha512$invalid",
        "$md5$invalid",
        "$scrypt$invalid",
        "$unknown$invalid",
    ],
)
def test_verify_rejects_unsupported_algorithms(
    hash_invalido,
):

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False


# ==========================================
# 11. HASHES ARGON2ID CORRUPTOS
# ==========================================

@pytest.mark.parametrize(
    "hash_invalido",
    [
        "$argon2id$",
        "$argon2id$invalid",
        "$argon2id$v=19",
        "$argon2id$v=19$m=65536,t=3,p=4",
        "$argon2id$v=19$m=65536,t=3,p=4$salt",
        "$argon2id$v=19$m=65536,t=3,p=4$!$!",
        "$argon2id$v=19$m=abc,t=3,p=4$salt$hash",
        "$argon2id$v=19$m=0,t=3,p=4$salt$hash",
        "$argon2id$v=19$m=65536,t=0,p=4$salt$hash",
        "$argon2id$v=19$m=65536,t=3,p=0$salt$hash",
    ],
)
def test_verify_rejects_corrupted_argon2_hashes(
    hash_invalido,
):

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False


def test_verify_rejects_truncated_hash(
    hash_valido,
):

    hash_truncado = hash_valido[:-10]

    assert verify_password(
        PASSWORD,
        hash_truncado,
    ) is False


def test_verify_rejects_modified_hash(
    hash_valido,
):

    segmentos = hash_valido.split("$")

    contenido = segmentos[-1]

    nuevo_caracter = (
        "A"
        if contenido[0] != "A"
        else "B"
    )

    segmentos[-1] = (
        nuevo_caracter
        + contenido[1:]
    )

    hash_modificado = "$".join(
        segmentos
    )

    assert verify_password(
        PASSWORD,
        hash_modificado,
    ) is False


def test_verify_rejects_modified_salt(
    hash_valido,
):

    segmentos = hash_valido.split("$")

    salt = segmentos[4]

    nuevo_caracter = (
        "A"
        if salt[0] != "A"
        else "B"
    )

    segmentos[4] = (
        nuevo_caracter
        + salt[1:]
    )

    hash_modificado = "$".join(
        segmentos
    )

    assert verify_password(
        PASSWORD,
        hash_modificado,
    ) is False


# ==========================================
# 12. COMPATIBILIDAD CON IMPLEMENTACIÓN ANTERIOR
# ==========================================

@pytest.mark.parametrize(
    "password",
    [
        PASSWORD,
        "A" * 8,
        "A" * 128,
        "ContraseñaAnterior123!",
        "🔐" * 128,
    ],
)
def test_legacy_hashes_remain_compatible(
    password,
):

    implementacion_anterior = (
        PasswordHash.recommended()
    )

    hash_anterior = (
        implementacion_anterior.hash(
            password
        )
    )

    assert verify_password(
        password,
        hash_anterior,
    ) is True


def test_new_hash_is_compatible_with_previous_implementation():

    implementacion_anterior = (
        PasswordHash.recommended()
    )

    nuevo_hash = hash_password(
        PASSWORD
    )

    assert implementacion_anterior.verify(
        PASSWORD,
        nuevo_hash,
    ) is True


# ==========================================
# 13. ERRORES CONTROLADOS DE LA BIBLIOTECA
# ==========================================

@pytest.mark.parametrize(
    "exception_class",
    [
        UnknownHashError,
        ValueError,
    ],
)
def test_verify_handles_expected_library_errors(
    hash_valido,
    monkeypatch,
    exception_class,
):

    verificador = Mock(
        side_effect=exception_class(
            SECRET_VALUE
        )
    )

    monkeypatch.setattr(
        password_module.password_hash,
        "verify",
        verificador,
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    verificador.assert_called_once_with(
        PASSWORD,
        hash_valido,
    )


def test_unexpected_verification_error_is_not_hidden(
    hash_valido,
    monkeypatch,
):

    error_original = RuntimeError(
        "Fallo interno simulado"
    )

    verificador = Mock(
        side_effect=error_original
    )

    monkeypatch.setattr(
        password_module.password_hash,
        "verify",
        verificador,
    )

    with pytest.raises(
        RuntimeError
    ) as error:

        verify_password(
            PASSWORD,
            hash_valido,
        )

    assert error.value is error_original


def test_hash_generation_error_is_not_hidden(
    monkeypatch,
):

    error_original = RuntimeError(
        "Fallo interno de hashing"
    )

    generador = Mock(
        side_effect=error_original
    )

    monkeypatch.setattr(
        password_module.password_hash,
        "hash",
        generador,
    )

    with pytest.raises(
        RuntimeError
    ) as error:

        hash_password(PASSWORD)

    assert error.value is error_original


# ==========================================
# 14. VALIDACIÓN ANTES DE EJECUTAR ARGON2
# ==========================================

@pytest.mark.parametrize(
    "password",
    [
        "",
        "1234567",
        "A" * 129,
        None,
        12345678,
        "Password123\ud800",
    ],
)
def test_invalid_password_does_not_execute_hashing(
    monkeypatch,
    password,
):

    generador = Mock()

    monkeypatch.setattr(
        password_module.password_hash,
        "hash",
        generador,
    )

    with pytest.raises(
        ValueError
    ):

        hash_password(password)

    generador.assert_not_called()


@pytest.mark.parametrize(
    "password",
    [
        "",
        "1234567",
        "A" * 129,
        None,
        12345678,
        "Password123\ud800",
    ],
)
def test_invalid_password_does_not_execute_verification(
    hash_valido,
    monkeypatch,
    password,
):

    verificador = Mock()

    monkeypatch.setattr(
        password_module.password_hash,
        "verify",
        verificador,
    )

    assert verify_password(
        password,
        hash_valido,
    ) is False

    verificador.assert_not_called()


def test_unsupported_hash_does_not_execute_verification(
    monkeypatch,
):

    verificador = Mock()

    monkeypatch.setattr(
        password_module.password_hash,
        "verify",
        verificador,
    )

    assert verify_password(
        PASSWORD,
        "$unknown$invalid",
    ) is False

    verificador.assert_not_called()


# ==========================================
# 15. SEGURIDAD DE LOGS
# ==========================================

def test_unsupported_algorithm_logs_are_sanitized(
    monkeypatch,
):

    logger_mock = Mock()

    monkeypatch.setattr(
        password_module,
        "logger",
        logger_mock,
    )

    hash_invalido = (
        f"$unknown${SECRET_VALUE}"
    )

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False

    logger_mock.warning.assert_called_once_with(
        "Algoritmo de contraseña no admitido"
    )

    registros = str(
        logger_mock.mock_calls
    )

    assert PASSWORD not in registros

    assert SECRET_VALUE not in registros

    assert hash_invalido not in registros


@pytest.mark.parametrize(
    "exception_class",
    [
        UnknownHashError,
        ValueError,
    ],
)
def test_verification_error_logs_are_sanitized(
    hash_valido,
    monkeypatch,
    exception_class,
):

    logger_mock = Mock()

    monkeypatch.setattr(
        password_module,
        "logger",
        logger_mock,
    )

    verificador = Mock(
        side_effect=exception_class(
            SECRET_VALUE
        )
    )

    monkeypatch.setattr(
        password_module.password_hash,
        "verify",
        verificador,
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    logger_mock.warning.assert_called_once_with(
        "Hash de contraseña inválido: tipo=%s",
        exception_class.__name__,
    )

    registros = str(
        logger_mock.mock_calls
    )

    assert PASSWORD not in registros

    assert SECRET_VALUE not in registros

    assert hash_valido not in registros


def test_valid_password_operations_do_not_log_secrets(
    monkeypatch,
):

    logger_mock = Mock()

    monkeypatch.setattr(
        password_module,
        "logger",
        logger_mock,
    )

    resultado = hash_password(
        PASSWORD
    )

    assert verify_password(
        PASSWORD,
        resultado,
    ) is True

    assert verify_password(
        OTHER_PASSWORD,
        resultado,
    ) is False

    assert logger_mock.mock_calls == []


def test_invalid_password_error_does_not_expose_password():

    password = SECRET_VALUE * 10

    with pytest.raises(
        ValueError
    ) as error:

        hash_password(password)

    assert password not in str(
        error.value
    )

    assert SECRET_VALUE not in str(
        error.value
    )


# ==========================================
# 16. CONCURRENCIA DE HASHING
# ==========================================

@pytest.mark.parametrize(
    "cantidad",
    [2, 4],
)
def test_concurrent_hash_generation(
    cantidad,
):

    with ThreadPoolExecutor(
        max_workers=cantidad
    ) as executor:

        hashes = list(
            executor.map(
                hash_password,
                [PASSWORD] * cantidad,
            )
        )

    assert len(set(hashes)) == cantidad

    for resultado in hashes:

        assert verify_password(
            PASSWORD,
            resultado,
        ) is True


@pytest.mark.parametrize(
    "cantidad",
    [2, 4],
)
def test_concurrent_password_verification(
    hash_valido,
    cantidad,
):

    def verificar(_):

        return verify_password(
            PASSWORD,
            hash_valido,
        )

    with ThreadPoolExecutor(
        max_workers=cantidad
    ) as executor:

        resultados = list(
            executor.map(
                verificar,
                range(cantidad),
            )
        )

    assert resultados == (
        [True] * cantidad
    )


def test_concurrent_valid_and_invalid_passwords(
    hash_valido,
):

    passwords = [
        PASSWORD,
        OTHER_PASSWORD,
        PASSWORD,
        OTHER_PASSWORD,
    ]

    def verificar(password):

        return verify_password(
            password,
            hash_valido,
        )

    with ThreadPoolExecutor(
        max_workers=4
    ) as executor:

        resultados = list(
            executor.map(
                verificar,
                passwords,
            )
        )

    assert resultados == [
        True,
        False,
        True,
        False,
    ]

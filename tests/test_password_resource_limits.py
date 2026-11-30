
import importlib

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from argon2 import Type, extract_parameters
from argon2.exceptions import InvalidHashError

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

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

SECRET_VALUE = "PYTEST_SENSITIVE_VALUE"


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture(scope="module")
def hash_valido():

    return hash_password(PASSWORD)


@pytest.fixture(scope="module")
def parametros_validos(hash_valido):

    return extract_parameters(hash_valido)


@pytest.fixture
def verificador_mock(monkeypatch):

    verificador = Mock(return_value=True)

    monkeypatch.setattr(
        password_module,
        "password_hash",
        SimpleNamespace(
            verify=verificador,
        ),
    )

    return verificador


# ==========================================
# 1. CONFIGURACIÓN DE SEGURIDAD
# ==========================================

@pytest.mark.parametrize(
    "constante,valor_esperado",
    [
        ("ARGON2_MEMORY_COST", 65536),
        ("ARGON2_TIME_COST", 3),
        ("ARGON2_PARALLELISM", 4),
        ("ARGON2_SALT_LENGTH", 16),
        ("ARGON2_HASH_LENGTH", 32),
        ("ARGON2_VERSION", 19),
        ("MAX_ENCODED_HASH_LENGTH", 512),
        ("MIN_ARGON2_MEMORY_COST", 19456),
        ("MAX_ARGON2_MEMORY_COST", 131072),
        ("MIN_ARGON2_TIME_COST", 2),
        ("MAX_ARGON2_TIME_COST", 5),
        ("MIN_ARGON2_PARALLELISM", 1),
        ("MAX_ARGON2_PARALLELISM", 8),
        ("MIN_ARGON2_SALT_LENGTH", 16),
        ("MAX_ARGON2_SALT_LENGTH", 32),
        ("MIN_ARGON2_HASH_LENGTH", 32),
        ("MAX_ARGON2_HASH_LENGTH", 64),
    ],
)
def test_resource_limit_configuration(
    constante,
    valor_esperado,
):

    assert getattr(
        password_module,
        constante,
    ) == valor_esperado


@pytest.mark.parametrize(
    "minimo,actual,maximo",
    [
        (
            "MIN_ARGON2_MEMORY_COST",
            "ARGON2_MEMORY_COST",
            "MAX_ARGON2_MEMORY_COST",
        ),
        (
            "MIN_ARGON2_TIME_COST",
            "ARGON2_TIME_COST",
            "MAX_ARGON2_TIME_COST",
        ),
        (
            "MIN_ARGON2_PARALLELISM",
            "ARGON2_PARALLELISM",
            "MAX_ARGON2_PARALLELISM",
        ),
        (
            "MIN_ARGON2_SALT_LENGTH",
            "ARGON2_SALT_LENGTH",
            "MAX_ARGON2_SALT_LENGTH",
        ),
        (
            "MIN_ARGON2_HASH_LENGTH",
            "ARGON2_HASH_LENGTH",
            "MAX_ARGON2_HASH_LENGTH",
        ),
    ],
)
def test_resource_limits_are_consistent(
    minimo,
    actual,
    maximo,
):

    assert (
        0
        < getattr(password_module, minimo)
        <= getattr(password_module, actual)
        <= getattr(password_module, maximo)
    )


# ==========================================
# 2. LONGITUD DEL HASH CODIFICADO
# ==========================================

@pytest.mark.parametrize(
    "longitud",
    [
        513,
        1024,
        4096,
        10000,
        100000,
    ],
)
def test_oversized_hash_is_rejected_before_parsing(
    monkeypatch,
    verificador_mock,
    longitud,
):

    prefijo = "$argon2id$"

    hash_invalido = prefijo + (
        "A" * (longitud - len(prefijo))
    )

    extractor = Mock()

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extractor,
    )

    assert len(hash_invalido) == longitud

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False

    extractor.assert_not_called()

    verificador_mock.assert_not_called()


def test_malformed_hash_at_maximum_length_is_rejected(
    monkeypatch,
    verificador_mock,
    parametros_validos,
):

    prefijo = "$argon2id$"

    hash_limite = prefijo + (
        "A" * (
            password_module.MAX_ENCODED_HASH_LENGTH
            - len(prefijo)
        )
    )

    extractor = Mock(
        return_value=parametros_validos
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extractor,
    )

    assert len(hash_limite) == 512

    assert verify_password(
        PASSWORD,
        hash_limite,
    ) is False

    extractor.assert_not_called()

    verificador_mock.assert_not_called()


# ==========================================
# 3. VALIDACIÓN ASCII
# ==========================================

@pytest.mark.parametrize(
    "hash_invalido",
    [
        "$argon2id$contraseña",
        "$argon2id$🔐",
        "$argon2id$áéíóú",
        "$argon2id$日本語",
        "$argon2id$\ud800",
        "$argon2id$\udfff",
    ],
)
def test_non_ascii_hash_is_rejected_before_parsing(
    monkeypatch,
    verificador_mock,
    hash_invalido,
):

    extractor = Mock()

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extractor,
    )

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False

    extractor.assert_not_called()

    verificador_mock.assert_not_called()


# ==========================================
# 4. ALGORITMOS NO ADMITIDOS
# ==========================================

@pytest.mark.parametrize(
    "hash_invalido",
    [
        "$argon2i$invalid",
        "$argon2d$invalid",
        "$2b$invalid",
        "$scrypt$invalid",
        "$sha256$invalid",
        "$unknown$invalid",
        "texto_plano",
    ],
)
def test_unsupported_algorithm_is_rejected_before_parsing(
    monkeypatch,
    verificador_mock,
    hash_invalido,
):

    extractor = Mock()

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extractor,
    )

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False

    extractor.assert_not_called()

    verificador_mock.assert_not_called()


# ==========================================
# 5. VERSIONES NO ADMITIDAS
# ==========================================

@pytest.mark.parametrize(
    "version",
    [
        -1,
        0,
        16,
        18,
        20,
        99,
    ],
)
def test_unsupported_argon2_versions(
    monkeypatch,
    verificador_mock,
    hash_valido,
    parametros_validos,
    version,
):

    parametros = replace(
        parametros_validos,
        version=version,
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        Mock(return_value=parametros),
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    verificador_mock.assert_not_called()


@pytest.mark.parametrize(
    "tipo",
    [
        Type.I,
        Type.D,
    ],
)
def test_unsupported_extracted_argon2_types(
    monkeypatch,
    verificador_mock,
    hash_valido,
    parametros_validos,
    tipo,
):

    parametros = replace(
        parametros_validos,
        type=tipo,
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        Mock(return_value=parametros),
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    verificador_mock.assert_not_called()


# ==========================================
# 6. PARÁMETROS FUERA DE LOS LÍMITES
# ==========================================

@pytest.mark.parametrize(
    "campo,valor",
    [
        # Memoria
        ("memory_cost", -1),
        ("memory_cost", 0),
        ("memory_cost", 19455),
        ("memory_cost", 131073),
        ("memory_cost", 1048576),
        ("memory_cost", 2147483647),

        # Iteraciones
        ("time_cost", -1),
        ("time_cost", 0),
        ("time_cost", 1),
        ("time_cost", 6),
        ("time_cost", 100),
        ("time_cost", 2147483647),

        # Paralelismo
        ("parallelism", -1),
        ("parallelism", 0),
        ("parallelism", 9),
        ("parallelism", 32),
        ("parallelism", 1024),

        # Salt
        ("salt_len", -1),
        ("salt_len", 0),
        ("salt_len", 15),
        ("salt_len", 33),
        ("salt_len", 128),

        # Hash
        ("hash_len", -1),
        ("hash_len", 0),
        ("hash_len", 31),
        ("hash_len", 65),
        ("hash_len", 256),
    ],
)
def test_out_of_range_parameters_are_rejected(
    monkeypatch,
    verificador_mock,
    hash_valido,
    parametros_validos,
    campo,
    valor,
):

    parametros = replace(
        parametros_validos,
        **{campo: valor},
    )

    extractor = Mock(
        return_value=parametros
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extractor,
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    extractor.assert_called_once_with(
        hash_valido
    )

    verificador_mock.assert_not_called()


# ==========================================
# 7. LÍMITES EXACTOS ADMITIDOS
# ==========================================

@pytest.mark.parametrize(
    "campo,valor",
    [
        ("memory_cost", 19456),
        ("memory_cost", 131072),
        ("time_cost", 2),
        ("time_cost", 5),
        ("parallelism", 1),
        ("parallelism", 8),
        ("salt_len", 16),
        ("salt_len", 32),
        ("hash_len", 32),
        ("hash_len", 64),
    ],
)
def test_exact_parameter_boundaries_are_accepted(
    monkeypatch,
    verificador_mock,
    hash_valido,
    parametros_validos,
    campo,
    valor,
):

    parametros = replace(
        parametros_validos,
        **{campo: valor},
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        Mock(return_value=parametros),
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is True

    verificador_mock.assert_called_once_with(
        PASSWORD,
        hash_valido,
    )


# ==========================================
# 8. COMBINACIONES DE PARÁMETROS
# ==========================================

@pytest.mark.parametrize(
    "cambios",
    [
        {
            "memory_cost": 19456,
            "time_cost": 2,
            "parallelism": 1,
            "salt_len": 16,
            "hash_len": 32,
        },
        {
            "memory_cost": 131072,
            "time_cost": 5,
            "parallelism": 8,
            "salt_len": 32,
            "hash_len": 64,
        },
        {
            "memory_cost": 65536,
            "time_cost": 3,
            "parallelism": 4,
            "salt_len": 16,
            "hash_len": 32,
        },
    ],
)
def test_valid_parameter_combinations(
    monkeypatch,
    verificador_mock,
    hash_valido,
    parametros_validos,
    cambios,
):

    parametros = replace(
        parametros_validos,
        **cambios,
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        Mock(return_value=parametros),
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is True

    verificador_mock.assert_called_once_with(
        PASSWORD,
        hash_valido,
    )


def test_multiple_invalid_parameters_are_rejected(
    monkeypatch,
    verificador_mock,
    hash_valido,
    parametros_validos,
):

    parametros = replace(
        parametros_validos,
        memory_cost=131073,
        time_cost=6,
        parallelism=9,
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        Mock(return_value=parametros),
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    verificador_mock.assert_not_called()


# ==========================================
# 9. HASHES MANIPULADOS
# ==========================================

@pytest.mark.parametrize(
    "original,reemplazo",
    [
        ("m=65536", "m=131073"),
        ("m=65536", "m=19455"),
        ("t=3", "t=6"),
        ("t=3", "t=1"),
        ("p=4", "p=9"),
        ("p=4", "p=0"),
        ("v=19", "v=16"),
        ("v=19", "v=20"),
    ],
)
def test_manipulated_hash_parameters_are_rejected(
    verificador_mock,
    hash_valido,
    original,
    reemplazo,
):

    assert original in hash_valido

    hash_manipulado = hash_valido.replace(
        original,
        reemplazo,
        1,
    )

    assert hash_manipulado != hash_valido

    assert verify_password(
        PASSWORD,
        hash_manipulado,
    ) is False

    verificador_mock.assert_not_called()


# ==========================================
# 10. HASHES CON FORMATO INVÁLIDO
# ==========================================

@pytest.mark.parametrize(
    "hash_invalido",
    [
        "$argon2id$",
        "$argon2id$invalid",
        "$argon2id$v=19",
        "$argon2id$v=19$m=65536,t=3,p=4",
        "$argon2id$v=19$m=abc,t=3,p=4$salt$hash",
        "$argon2id$v=19$m=65536,t=abc,p=4$salt$hash",
        "$argon2id$v=19$m=65536,t=3,p=abc$salt$hash",
    ],
)
def test_malformed_hash_never_reaches_verifier(
    verificador_mock,
    hash_invalido,
):

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False

    verificador_mock.assert_not_called()


# ==========================================
# 11. ERRORES DEL EXTRACTOR
# ==========================================

@pytest.mark.parametrize(
    "exception_class",
    [
        InvalidHashError,
        ValueError,
        TypeError,
    ],
)
def test_expected_parameter_extraction_errors(
    monkeypatch,
    verificador_mock,
    hash_valido,
    exception_class,
):

    extractor = Mock(
        side_effect=exception_class(
            SECRET_VALUE
        )
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extractor,
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    verificador_mock.assert_not_called()


def test_unexpected_extraction_error_is_not_hidden(
    monkeypatch,
    verificador_mock,
    hash_valido,
):

    error_original = RuntimeError(
        "Fallo interno simulado"
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        Mock(side_effect=error_original),
    )

    with pytest.raises(RuntimeError) as error:

        verify_password(
            PASSWORD,
            hash_valido,
        )

    assert error.value is error_original

    verificador_mock.assert_not_called()


# ==========================================
# 12. ORDEN DE EJECUCIÓN
# ==========================================

def test_parameters_are_checked_before_verification(
    monkeypatch,
    hash_valido,
    parametros_validos,
):

    operaciones = []

    def extraer(hashed_password):

        operaciones.append(
            "extract_parameters"
        )

        assert hashed_password == hash_valido

        return parametros_validos

    def verificar(plain_password, hashed_password):

        operaciones.append(
            "verify"
        )

        assert plain_password == PASSWORD

        assert hashed_password == hash_valido

        return True

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extraer,
    )

    monkeypatch.setattr(
        password_module,
        "password_hash",
        SimpleNamespace(
            verify=verificar,
        ),
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is True

    assert operaciones == [
        "extract_parameters",
        "verify",
    ]


@pytest.mark.parametrize(
    "password",
    [
        "",
        "1234567",
        "A" * 129,
        None,
        "Password123\ud800",
    ],
)
def test_invalid_password_prevents_parameter_extraction(
    monkeypatch,
    verificador_mock,
    hash_valido,
    password,
):

    extractor = Mock()

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        extractor,
    )

    assert verify_password(
        password,
        hash_valido,
    ) is False

    extractor.assert_not_called()

    verificador_mock.assert_not_called()


# ==========================================
# 13. COMPATIBILIDAD CRIPTOGRÁFICA REAL
# ==========================================

@pytest.mark.parametrize(
    "memory_cost,time_cost,parallelism,salt_len,hash_len",
    [
        (19456, 2, 1, 16, 32),
        (32768, 2, 2, 16, 32),
        (65536, 3, 4, 16, 32),
        (32768, 2, 1, 32, 64),
    ],
)
def test_real_hashes_with_allowed_parameters(
    memory_cost,
    time_cost,
    parallelism,
    salt_len,
    hash_len,
):

    hasher = PasswordHash(
        (
            Argon2Hasher(
                memory_cost=memory_cost,
                time_cost=time_cost,
                parallelism=parallelism,
                salt_len=salt_len,
                hash_len=hash_len,
                type=Type.ID,
            ),
        )
    )

    resultado = hasher.hash(PASSWORD)

    assert verify_password(
        PASSWORD,
        resultado,
    ) is True

    assert verify_password(
        OTHER_PASSWORD,
        resultado,
    ) is False


def test_real_hash_below_minimum_is_rejected(
    verificador_mock,
):

    hasher = PasswordHash(
        (
            Argon2Hasher(
                memory_cost=8192,
                time_cost=2,
                parallelism=1,
                salt_len=16,
                hash_len=32,
                type=Type.ID,
            ),
        )
    )

    resultado = hasher.hash(PASSWORD)

    assert verify_password(
        PASSWORD,
        resultado,
    ) is False

    verificador_mock.assert_not_called()


# ==========================================
# 14. SEGURIDAD DE LOGS
# ==========================================

@pytest.mark.parametrize(
    "hash_invalido",
    [
        "$argon2id$" + SECRET_VALUE * 30,
        "$argon2id$🔐" + SECRET_VALUE,
        "$unknown$" + SECRET_VALUE,
        "$argon2id$" + SECRET_VALUE,
    ],
)
def test_rejected_hash_logs_are_sanitized(
    monkeypatch,
    verificador_mock,
    hash_invalido,
):

    logger_mock = Mock()

    monkeypatch.setattr(
        password_module,
        "logger",
        logger_mock,
    )

    assert verify_password(
        PASSWORD,
        hash_invalido,
    ) is False

    assert logger_mock.warning.called

    registros = str(
        logger_mock.mock_calls
    )

    assert PASSWORD not in registros

    assert SECRET_VALUE not in registros

    assert hash_invalido not in registros

    verificador_mock.assert_not_called()


@pytest.mark.parametrize(
    "exception_class",
    [
        InvalidHashError,
        ValueError,
        TypeError,
    ],
)
def test_parameter_extraction_logs_are_sanitized(
    monkeypatch,
    verificador_mock,
    hash_valido,
    exception_class,
):

    logger_mock = Mock()

    monkeypatch.setattr(
        password_module,
        "logger",
        logger_mock,
    )

    monkeypatch.setattr(
        password_module,
        "extract_parameters",
        Mock(
            side_effect=exception_class(
                SECRET_VALUE
            )
        ),
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is False

    assert logger_mock.warning.called

    registros = str(
        logger_mock.mock_calls
    )

    assert PASSWORD not in registros

    assert SECRET_VALUE not in registros

    assert hash_valido not in registros

    verificador_mock.assert_not_called()


def test_valid_verification_does_not_generate_warnings(
    monkeypatch,
    hash_valido,
):

    logger_mock = Mock()

    monkeypatch.setattr(
        password_module,
        "logger",
        logger_mock,
    )

    assert verify_password(
        PASSWORD,
        hash_valido,
    ) is True

    assert verify_password(
        OTHER_PASSWORD,
        hash_valido,
    ) is False

    logger_mock.warning.assert_not_called()

from unittest.mock import patch

import pytest

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)

from app.config import CORS_ORIGINS

from app.exceptions.base import (
    AppException,
    InternalServerError,
)

from app.exceptions.handlers import (
    app_exception_handler,
    request_validation_exception_handler,
    http_exception_handler,
    unhandled_exception_handler,
)

from app.exceptions.security_exceptions import (
    TokenRequeridoError,
    TokenInvalidoError,
    SesionInvalidaError,
    RefreshTokenInvalidoError,
    PermisoDenegadoError,
    UltimoAdministradorActivoError,
)

from app.main import app, application


# ==========================================
# CONSTANTES
# ==========================================

SECRET_VALUE = "PYTEST_SENSITIVE_VALUE_123456"

UNTRUSTED_ORIGIN = "https://untrusted.invalid"

TEST_ORIGIN = "https://frontend.example.com"

INTERNAL_ERROR_RESPONSE = {
    "ok": False,
    "error": {
        "code": "internal_server_error",
        "message": "Error interno del sistema",
    },
}


# ==========================================
# HELPERS
# ==========================================

def verificar_status(response, status_esperado):

    assert response.status_code == status_esperado, (
        f"HTTP esperado: {status_esperado}. "
        f"HTTP recibido: {response.status_code}"
    )


def verificar_headers_seguridad(response):

    assert response.headers.get(
        "Cache-Control"
    ) == "no-store"

    assert response.headers.get(
        "Pragma"
    ) == "no-cache"


def verificar_error(response, status, codigo):

    verificar_status(response, status)

    data = response.json()

    assert set(data) == {"ok", "error"}

    assert data["ok"] is False

    assert set(data["error"]) == {
        "code",
        "message",
    }

    assert data["error"]["code"] == codigo

    assert isinstance(
        data["error"]["message"],
        str,
    )

    assert data["error"]["message"]

    verificar_headers_seguridad(response)


def verificar_sin_datos_sensibles(response):

    assert SECRET_VALUE not in response.text

    assert "Traceback" not in response.text

    assert "RuntimeError" not in response.text


def verificar_error_validacion(response):

    verificar_status(response, 422)

    verificar_headers_seguridad(response)

    data = response.json()

    assert set(data) == {"detail"}

    assert isinstance(data["detail"], list)

    assert data["detail"]

    for error in data["detail"]:

        assert set(error) == {
            "type",
            "loc",
            "msg",
        }

        assert isinstance(error["loc"], list)

        assert "input" not in error

        assert "ctx" not in error

    verificar_sin_datos_sensibles(response)

    return data["detail"]


def obtener_origen_permitido():

    assert CORS_ORIGINS, (
        "Debe existir al menos un origen CORS."
    )

    assert "*" not in CORS_ORIGINS, (
        "No se permite CORS wildcard "
        "con autenticación mediante cookies."
    )

    return CORS_ORIGINS[0]


# ==========================================
# APLICACIÓN AISLADA PARA PRUEBAS
# ==========================================

@pytest.fixture
def isolated_client():

    test_app = FastAPI(debug=False)

    test_app.add_exception_handler(
        AppException,
        app_exception_handler,
    )

    test_app.add_exception_handler(
        RequestValidationError,
        request_validation_exception_handler,
    )

    test_app.add_exception_handler(
        StarletteHTTPException,
        http_exception_handler,
    )

    test_app.add_exception_handler(
        Exception,
        unhandled_exception_handler,
    )

    # ======================================
    # EXCEPCIONES CONTROLADAS
    # ======================================

    @test_app.get("/controlled/{error_type}")
    def controlled_error(error_type: str):

        errores = {
            "authentication_required": (
                TokenRequeridoError
            ),
            "invalid_token": (
                TokenInvalidoError
            ),
            "invalid_session": (
                SesionInvalidaError
            ),
            "invalid_refresh_token": (
                RefreshTokenInvalidoError
            ),
            "permission_denied": (
                PermisoDenegadoError
            ),
            "last_active_admin": (
                UltimoAdministradorActivoError
            ),
        }

        raise errores[error_type]()

    # ======================================
    # ERROR INTERNO CONTROLADO
    # ======================================

    @test_app.get("/internal-error")
    def internal_error():

        raise InternalServerError(
            SECRET_VALUE
        )

    # ======================================
    # ERROR INTERNO INESPERADO
    # ======================================

    @test_app.get("/unexpected-error")
    def unexpected_error():

        raise RuntimeError(
            SECRET_VALUE
        )

    # ======================================
    # EXCEPCIONES HTTP NATIVAS
    # ======================================

    @test_app.get("/http-error/{status_code}")
    def native_http_error(status_code: int):

        raise HTTPException(
            status_code=status_code,
            detail=SECRET_VALUE,
        )

    # ======================================
    # HEADERS HTTP ORIGINALES
    # ======================================

    @test_app.get("/retry-after")
    def retry_after():

        raise HTTPException(
            status_code=429,
            detail=SECRET_VALUE,
            headers={
                "Retry-After": "60",
            },
        )

    @test_app.get("/authenticate")
    def authenticate():

        raise HTTPException(
            status_code=401,
            detail=SECRET_VALUE,
            headers={
                "WWW-Authenticate": "Bearer",
            },
        )

    @test_app.get("/cache-error")
    def cache_error():

        raise HTTPException(
            status_code=400,
            detail=SECRET_VALUE,
            headers={
                "cache-control": "public",
                "pragma": "cache",
                "content-length": "999",
                "content-type": "text/plain",
            },
        )

    # ======================================
    # RUTAS DINÁMICAS Y LOGS
    # ======================================

    @test_app.get("/dynamic/{value}")
    def dynamic_error(value: str):

        raise InternalServerError(value)

    # ======================================
    # VALIDACIÓN SINTÉTICA
    # ======================================

    @test_app.post("/auth/synthetic-validation")
    def synthetic_validation():

        raise RequestValidationError(
            [
                {
                    "type": "value_error",
                    "loc": (
                        "body",
                        SECRET_VALUE,
                    ),
                    "msg": SECRET_VALUE,
                    "input": SECRET_VALUE,
                    "ctx": {
                        "error": SECRET_VALUE,
                    },
                },
            ],
            body={
                "password": SECRET_VALUE,
            },
        )

    # ======================================
    # CORS EXTERNO
    # ======================================

    test_application = CORSMiddleware(
        app=test_app,
        allow_origins=[TEST_ORIGIN],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    with TestClient(
        test_application,
        raise_server_exceptions=False,
    ) as http_client:

        yield http_client


# ==========================================
# 1. REGISTRO REAL DE MANEJADORES
# ==========================================

def test_application_exception_handlers_registered():

    assert app.exception_handlers[
        AppException
    ] is app_exception_handler

    assert app.exception_handlers[
        RequestValidationError
    ] is request_validation_exception_handler

    assert app.exception_handlers[
        StarletteHTTPException
    ] is http_exception_handler

    assert app.exception_handlers[
        Exception
    ] is unhandled_exception_handler


def test_application_debug_is_disabled():

    assert app.debug is False


def test_application_has_external_cors():

    assert isinstance(
        application,
        CORSMiddleware,
    )

    assert application.app is app


# ==========================================
# 2. ERRORES HTTP REALES
# ==========================================

def test_http_not_found(client):

    response = client.get(
        "/pytest-route-not-found"
    )

    verificar_error(
        response,
        404,
        "not_found",
    )


def test_http_method_not_allowed(client):

    response = client.put("/health")

    verificar_error(
        response,
        405,
        "method_not_allowed",
    )

    assert "GET" in response.headers.get(
        "Allow",
        "",
    )


def test_missing_bearer_token(client):

    response = client.get("/users/me")

    verificar_error(
        response,
        401,
        "authentication_required",
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == "Bearer"


def test_invalid_bearer_token(client):

    response = client.get(
        "/users/me",
        headers={
            "Authorization": (
                f"Bearer {SECRET_VALUE}"
            ),
        },
    )

    verificar_error(
        response,
        401,
        "invalid_token",
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == 'Bearer error="invalid_token"'

    verificar_sin_datos_sensibles(response)


def test_operator_permission_denied(
    operator_client,
):

    response = operator_client.get("/users")

    verificar_error(
        response,
        403,
        "permission_denied",
    )

    assert "WWW-Authenticate" not in (
        response.headers
    )


# ==========================================
# 3. VALIDACIONES HTTP REALES
# ==========================================

def test_malformed_json_is_sanitized(client):

    response = client.post(
        "/auth/login",
        content=(
            '{"usuario":"pytest_user",'
            f'"password":"{SECRET_VALUE}"'
        ),
        headers={
            "Content-Type": "application/json",
        },
    )

    errores = verificar_error_validacion(
        response
    )

    assert any(
        error["type"] == "json_invalid"
        for error in errores
    )


def test_login_extra_field_is_sanitized(client):

    response = client.post(
        "/auth/login",
        json={
            "usuario": "pytest_user",
            "password": SECRET_VALUE,
            SECRET_VALUE: SECRET_VALUE,
        },
    )

    errores = verificar_error_validacion(
        response
    )

    assert any(
        error["type"] == "extra_forbidden"
        and error["loc"] == ["body", "campo"]
        for error in errores
    )


def test_login_invalid_password_is_sanitized(
    client,
):

    response = client.post(
        "/auth/login",
        json={
            "usuario": "pytest_user",
            "password": {
                SECRET_VALUE: SECRET_VALUE,
            },
        },
    )

    verificar_error_validacion(response)


def test_login_multiple_errors_are_sanitized(
    client,
):

    response = client.post(
        "/auth/login",
        json={
            "usuario": 123,
            "password": {
                "value": SECRET_VALUE,
            },
            SECRET_VALUE: SECRET_VALUE,
        },
    )

    errores = verificar_error_validacion(
        response
    )

    assert len(errores) >= 3


def test_user_path_validation_is_sanitized(
    admin_client,
):

    response = admin_client.get(
        f"/users/{SECRET_VALUE}"
    )

    errores = verificar_error_validacion(
        response
    )

    assert any(
        error["loc"] == [
            "path",
            "usuario_id",
        ]
        for error in errores
    )


# ==========================================
# 4. EXCEPCIONES DE APLICACIÓN
# ==========================================

@pytest.mark.parametrize(
    "codigo,status,authenticate",
    [
        (
            "authentication_required",
            401,
            "Bearer",
        ),
        (
            "invalid_token",
            401,
            'Bearer error="invalid_token"',
        ),
        (
            "invalid_session",
            401,
            'Bearer error="invalid_token"',
        ),
        (
            "invalid_refresh_token",
            401,
            None,
        ),
        (
            "permission_denied",
            403,
            None,
        ),
        (
            "last_active_admin",
            409,
            None,
        ),
    ],
)
def test_controlled_application_errors(
    isolated_client,
    codigo,
    status,
    authenticate,
):

    response = isolated_client.get(
        f"/controlled/{codigo}"
    )

    verificar_error(
        response,
        status,
        codigo,
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == authenticate


# ==========================================
# 5. ERRORES INTERNOS
# ==========================================

def test_controlled_internal_error(
    isolated_client,
):

    response = isolated_client.get(
        "/internal-error"
    )

    verificar_status(response, 500)

    verificar_headers_seguridad(response)

    assert response.json() == (
        INTERNAL_ERROR_RESPONSE
    )

    verificar_sin_datos_sensibles(response)


def test_unexpected_internal_error(
    isolated_client,
):

    response = isolated_client.get(
        "/unexpected-error"
    )

    verificar_status(response, 500)

    verificar_headers_seguridad(response)

    assert response.json() == (
        INTERNAL_ERROR_RESPONSE
    )

    verificar_sin_datos_sensibles(response)


# ==========================================
# 6. EXCEPCIONES HTTP NATIVAS
# ==========================================

@pytest.mark.parametrize(
    "status,codigo",
    [
        (400, "bad_request"),
        (401, "authentication_required"),
        (403, "permission_denied"),
        (404, "not_found"),
        (405, "method_not_allowed"),
        (409, "conflict"),
        (413, "payload_too_large"),
        (415, "unsupported_media_type"),
        (422, "validation_error"),
        (429, "too_many_requests"),
        (418, "http_error"),
        (500, "internal_server_error"),
        (503, "internal_server_error"),
    ],
)
def test_native_http_errors_are_sanitized(
    isolated_client,
    status,
    codigo,
):

    response = isolated_client.get(
        f"/http-error/{status}"
    )

    verificar_error(
        response,
        status,
        codigo,
    )

    verificar_sin_datos_sensibles(response)


@pytest.mark.parametrize(
    "status",
    [204, 205, 304],
)
def test_http_status_without_body(
    isolated_client,
    status,
):

    response = isolated_client.get(
        f"/http-error/{status}"
    )

    verificar_status(response, status)

    verificar_headers_seguridad(response)

    assert response.content == b""


# ==========================================
# 7. HEADERS HTTP
# ==========================================

def test_retry_after_header_is_preserved(
    isolated_client,
):

    response = isolated_client.get(
        "/retry-after"
    )

    verificar_error(
        response,
        429,
        "too_many_requests",
    )

    assert response.headers.get(
        "Retry-After"
    ) == "60"


def test_www_authenticate_header_is_preserved(
    isolated_client,
):

    response = isolated_client.get(
        "/authenticate"
    )

    verificar_error(
        response,
        401,
        "authentication_required",
    )

    assert response.headers.get(
        "WWW-Authenticate"
    ) == "Bearer"


def test_insecure_cache_headers_are_overridden(
    isolated_client,
):

    response = isolated_client.get(
        "/cache-error"
    )

    verificar_error(
        response,
        400,
        "bad_request",
    )

    assert response.headers.get(
        "Content-Type"
    ).startswith("application/json")

    assert int(
        response.headers["Content-Length"]
    ) == len(response.content)

    assert len(
        response.headers.get_list(
            "Cache-Control"
        )
    ) == 1


# ==========================================
# 8. SANITIZACIÓN Y LOGS
# ==========================================

def test_internal_error_logs_are_sanitized(
    isolated_client,
):

    with patch(
        "app.exceptions.handlers.logger.error"
    ) as mock_error:

        response = isolated_client.get(
            "/internal-error"
        )

    verificar_status(response, 500)

    mock_error.assert_called_once()

    assert SECRET_VALUE not in repr(
        mock_error.call_args
    )


def test_unexpected_error_logs_are_sanitized(
    isolated_client,
):

    with patch(
        "app.exceptions.handlers.logger.error"
    ) as mock_error:

        response = isolated_client.get(
            "/unexpected-error"
        )

    verificar_status(response, 500)

    mock_error.assert_called_once()

    assert SECRET_VALUE not in repr(
        mock_error.call_args
    )


def test_dynamic_path_logs_use_route_template(
    isolated_client,
):

    with patch(
        "app.exceptions.handlers.logger.error"
    ) as mock_error:

        response = isolated_client.get(
            f"/dynamic/{SECRET_VALUE}",
            params={
                "secret": SECRET_VALUE,
            },
        )

    verificar_status(response, 500)

    mock_error.assert_called_once()

    argumentos = repr(
        mock_error.call_args
    )

    assert SECRET_VALUE not in argumentos

    assert "/dynamic/{value}" in argumentos


def test_validation_logs_are_sanitized(
    isolated_client,
):

    with patch(
        "app.exceptions.handlers.logger.warning"
    ) as mock_warning:

        response = isolated_client.post(
            "/auth/synthetic-validation"
        )

    errores = verificar_error_validacion(
        response
    )

    mock_warning.assert_called_once()

    assert SECRET_VALUE not in repr(
        mock_warning.call_args
    )

    assert errores[0]["loc"] == [
        "body",
        "campo",
    ]


# ==========================================
# 9. CORS REAL
# ==========================================

def test_cors_allowed_origin(client):

    origen = obtener_origen_permitido()

    response = client.get(
        "/health",
        headers={
            "Origin": origen,
        },
    )

    verificar_status(response, 200)

    assert response.headers.get(
        "Access-Control-Allow-Origin"
    ) == origen

    assert response.headers.get(
        "Access-Control-Allow-Credentials"
    ) == "true"

    assert "origin" in response.headers.get(
        "Vary",
        "",
    ).lower()


def test_cors_untrusted_origin(client):

    assert UNTRUSTED_ORIGIN not in CORS_ORIGINS

    response = client.get(
        "/health",
        headers={
            "Origin": UNTRUSTED_ORIGIN,
        },
    )

    verificar_status(response, 200)

    assert "Access-Control-Allow-Origin" not in (
        response.headers
    )


def test_cors_without_origin(client):

    response = client.get("/health")

    verificar_status(response, 200)

    assert "Access-Control-Allow-Origin" not in (
        response.headers
    )


def test_cors_allowed_preflight(client):

    origen = obtener_origen_permitido()

    response = client.options(
        "/auth/login",
        headers={
            "Origin": origen,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "content-type, authorization"
            ),
        },
    )

    verificar_status(response, 200)

    assert response.headers.get(
        "Access-Control-Allow-Origin"
    ) == origen

    assert response.headers.get(
        "Access-Control-Allow-Credentials"
    ) == "true"

    assert "POST" in response.headers.get(
        "Access-Control-Allow-Methods",
        "",
    )

    headers = response.headers.get(
        "Access-Control-Allow-Headers",
        "",
    ).lower()

    assert "content-type" in headers

    assert "authorization" in headers


def test_cors_untrusted_preflight(client):

    response = client.options(
        "/auth/login",
        headers={
            "Origin": UNTRUSTED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "content-type"
            ),
        },
    )

    verificar_status(response, 400)

    assert "Access-Control-Allow-Origin" not in (
        response.headers
    )


def test_cors_on_authentication_error(client):

    origen = obtener_origen_permitido()

    response = client.get(
        "/users/me",
        headers={
            "Origin": origen,
        },
    )

    verificar_error(
        response,
        401,
        "authentication_required",
    )

    assert response.headers.get(
        "Access-Control-Allow-Origin"
    ) == origen


def test_cors_on_not_found_error(client):

    origen = obtener_origen_permitido()

    response = client.get(
        "/pytest-route-not-found",
        headers={
            "Origin": origen,
        },
    )

    verificar_error(
        response,
        404,
        "not_found",
    )

    assert response.headers.get(
        "Access-Control-Allow-Origin"
    ) == origen


def test_cors_on_validation_error(client):

    origen = obtener_origen_permitido()

    response = client.post(
        "/auth/login",
        json={},
        headers={
            "Origin": origen,
        },
    )

    verificar_error_validacion(response)

    assert response.headers.get(
        "Access-Control-Allow-Origin"
    ) == origen


# ==========================================
# 10. CORS SOBRE ERRORES INTERNOS
# ==========================================

@pytest.mark.parametrize(
    "endpoint",
    [
        "/internal-error",
        "/unexpected-error",
    ],
)
def test_cors_on_internal_errors(
    isolated_client,
    endpoint,
):

    response = isolated_client.get(
        endpoint,
        headers={
            "Origin": TEST_ORIGIN,
        },
    )

    verificar_status(response, 500)

    verificar_headers_seguridad(response)

    assert response.headers.get(
        "Access-Control-Allow-Origin"
    ) == TEST_ORIGIN

    assert response.headers.get(
        "Access-Control-Allow-Credentials"
    ) == "true"

    assert response.json() == (
        INTERNAL_ERROR_RESPONSE
    )


def test_cors_rejects_untrusted_internal_error(
    isolated_client,
):

    response = isolated_client.get(
        "/unexpected-error",
        headers={
            "Origin": UNTRUSTED_ORIGIN,
        },
    )

    verificar_status(response, 500)

    assert "Access-Control-Allow-Origin" not in (
        response.headers
    )

    verificar_sin_datos_sensibles(response)


# ==========================================
# 11. CORS SOBRE LA APLICACIÓN REAL
# ==========================================

def test_real_application_cors_on_unexpected_error(
    monkeypatch,
):

    origen = obtener_origen_permitido()

    original_asgi = app.router.middleware_stack

    async def failing_asgi(
        scope,
        receive,
        send,
    ):

        # Provocar el error únicamente en HTTP.
        # No interrumpir otros protocolos.

        if scope["type"] == "http":

            raise RuntimeError(
                SECRET_VALUE
            )

        await original_asgi(
            scope,
            receive,
            send,
        )

    monkeypatch.setattr(
        app.router,
        "middleware_stack",
        failing_asgi,
    )

    # No ejecutar el lifespan ni el bootstrap
    # del administrador durante esta prueba.

    local_client = TestClient(
        application,
        raise_server_exceptions=False,
    )

    try:

        response = local_client.get(
            "/health",
            headers={
                "Origin": origen,
            },
        )

    finally:

        local_client.close()

    verificar_status(response, 500)

    verificar_headers_seguridad(response)

    assert response.json() == (
        INTERNAL_ERROR_RESPONSE
    )

    assert response.headers.get(
        "Access-Control-Allow-Origin"
    ) == origen

    assert response.headers.get(
        "Access-Control-Allow-Credentials"
    ) == "true"

    verificar_sin_datos_sensibles(response)
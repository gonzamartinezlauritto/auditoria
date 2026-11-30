from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)

from starlette.responses import Response

from app.core.logger import logger
from app.exceptions.base import AppException

# ==========================================
# CÓDIGOS DE AUTENTICACIÓN BEARER
# ==========================================

BEARER_ERROR_CODES = frozenset({
    "authentication_required",
    "invalid_token",
    "invalid_session",
})


# ==========================================
# CÓDIGOS Y MENSAJES SEGUROS HTTP
# ==========================================

HTTP_ERROR_MESSAGES = {
    400: (
        "bad_request",
        "La solicitud es inválida.",
    ),
    401: (
        "authentication_required",
        "Se requiere autenticación.",
    ),
    403: (
        "permission_denied",
        "No posee permisos para realizar esta operación.",
    ),
    404: (
        "not_found",
        "El recurso solicitado no existe.",
    ),
    405: (
        "method_not_allowed",
        "El método HTTP no está permitido.",
    ),
    409: (
        "conflict",
        "La solicitud presenta un conflicto.",
    ),
    413: (
        "payload_too_large",
        "El tamaño de la solicitud supera el límite permitido.",
    ),
    415: (
        "unsupported_media_type",
        "El tipo de contenido no está permitido.",
    ),
    422: (
        "validation_error",
        "La solicitud contiene datos inválidos.",
    ),
    429: (
        "too_many_requests",
        "Se realizaron demasiadas solicitudes.",
    ),
}

# ==========================================
# CAMPOS PERMITIDOS EN ERRORES DE AUTH
# ==========================================

AUTH_VALIDATION_FIELDS = frozenset({
    "body",
    "usuario",
    "password",
    "current_password",
    "new_password",
})


# ==========================================
# CAMPOS PERMITIDOS EN ERRORES DE USERS
# ==========================================

USER_VALIDATION_FIELDS = frozenset({
    "body",
    "path",
    "usuario_id",
    "username",
    "nombre",
    "email",
    "password",
    "rol",
    "activo",
})


# ==========================================
# MENSAJES SEGUROS DE VALIDACIÓN
# ==========================================

VALIDATION_MESSAGES = {
    "missing": (
        "Campo obligatorio."
    ),
    "string_type": (
        "Debe ser una cadena de texto."
    ),
    "string_too_short": (
        "La longitud es inferior a la permitida."
    ),
    "string_too_long": (
        "La longitud supera la permitida."
    ),
    "too_short": (
        "La longitud es inferior a la permitida."
    ),
    "too_long": (
        "La longitud supera la permitida."
    ),
    "extra_forbidden": (
        "Campo adicional no permitido."
    ),
    "json_invalid": (
        "El cuerpo de la solicitud no es un JSON válido."
    ),
    "model_attributes_type": (
        "El cuerpo de la solicitud es inválido."
    ),
    "model_type": (
        "El cuerpo de la solicitud es inválido."
    ),
    "value_error": (
        "El valor ingresado no es válido."
    ),
    "int_parsing": (
        "Debe ser un número entero."
    ),
    "int_type": (
        "Debe ser un número entero."
    ),
    "bool_parsing": (
        "Debe ser un valor booleano."
    ),
    "bool_type": (
        "Debe ser un valor booleano."
    ),
    "literal_error": (
        "El valor ingresado no está permitido."
    ),
    "greater_than": (
        "El valor debe ser superior al mínimo permitido."
    ),
    "greater_than_equal": (
        "El valor es inferior al mínimo permitido."
    ),
    "less_than": (
        "El valor debe ser inferior al máximo permitido."
    ),
    "less_than_equal": (
        "El valor supera el máximo permitido."
    ),
    "passwords_must_be_different": (
        "La nueva contraseña debe ser diferente "
        "de la contraseña actual."
    ),
    "email_too_long": (
        "El correo electrónico no puede superar "
        "los 150 caracteres."
    ),
    "invalid_role": (
        "Rol inválido. Valores permitidos: "
        "admin, operador y consulta."
    ),
    "empty_update": (
        "Debe enviar al menos un campo "
        "para actualizar el usuario."
    ),
    "null_field_not_allowed": (
        "Los campos enviados no pueden "
        "contener valores nulos."
    ),
}


# ==========================================
# HEADERS DE SEGURIDAD
# ==========================================

def _obtener_headers_seguridad() -> dict[str, str]:

    return {
        "Cache-Control": "no-store",
        "Pragma": "no-cache",
    }


# ==========================================
# RUTA SEGURA PARA LOGS
# ==========================================

def _obtener_ruta_segura(
    request: Request,
) -> str:
    """
    Obtiene la plantilla de la ruta registrada.

    Evita registrar parámetros dinámicos, query strings
    o valores arbitrarios enviados por el cliente.
    """

    route = request.scope.get("route")

    ruta = getattr(route, "path", None)

    if isinstance(ruta, str) and ruta:
        return ruta

    return "ruta_no_identificada"


# ==========================================
# CAMPOS PERMITIDOS SEGÚN ENDPOINT
# ==========================================

def _obtener_campos_permitidos(
    request: Request,
) -> frozenset[str] | None:

    path = request.url.path

    if path == "/auth" or path.startswith("/auth/"):
        return AUTH_VALIDATION_FIELDS

    if path == "/users" or path.startswith("/users/"):
        return USER_VALIDATION_FIELDS

    return None


# ==========================================
# SANITIZACIÓN DE UBICACIONES
# ==========================================

def _sanitizar_ubicacion(
    ubicacion: tuple | list,
    tipo: str,
    campos_permitidos: frozenset[str] | None,
) -> list[str | int]:
    """
    Sanitiza la ubicación de un error de validación.

    En endpoints sensibles solamente permite nombres
    de campos conocidos.
    """

    # Un nombre de campo adicional podría contener
    # información sensible enviada por el cliente.
    if tipo == "extra_forbidden":
        return ["body", "campo"]

    ubicacion_segura = []

    for campo in ubicacion:

        if campos_permitidos is not None:

            if (
                isinstance(campo, str)
                and campo in campos_permitidos
            ):
                ubicacion_segura.append(campo)

            else:
                ubicacion_segura.append("campo")

        else:

            if isinstance(campo, (str, int)):
                ubicacion_segura.append(campo)

            else:
                ubicacion_segura.append("campo")

    return ubicacion_segura


# ==========================================
# MANEJADOR GLOBAL DE EXCEPCIONES
# ==========================================

async def app_exception_handler(
    request: Request,
    exc: AppException,
) -> JSONResponse:

    status_code = exc.status_code

    # ======================================
    # REGISTRO SEGURO DEL ERROR
    # ======================================

    log_method = (
        logger.error
        if status_code >= 500
        else logger.warning
    )

    log_method(
        "Error de aplicación: "
        "status=%s code=%s method=%s path=%s",
        status_code,
        exc.code,
        request.method,
        _obtener_ruta_segura(request),
    )

    # ======================================
    # HEADERS DE SEGURIDAD
    # ======================================

    headers = _obtener_headers_seguridad()

    if (
        status_code == 401
        and exc.code in BEARER_ERROR_CODES
    ):

        if exc.code == "authentication_required":

            headers["WWW-Authenticate"] = "Bearer"

        else:

            headers["WWW-Authenticate"] = (
                'Bearer error="invalid_token"'
            )

    # ======================================
    # RESPUESTA ESTANDARIZADA
    # ======================================

    message = (
        "Error interno del sistema"
        if status_code >= 500
        else exc.message
    )

    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={
            "ok": False,
            "error": {
                "code": exc.code,
                "message": message,
            },
        },
    )


# ==========================================
# MANEJADOR DE ERRORES DE VALIDACIÓN
# ==========================================

async def request_validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:

    errores = exc.errors()

    campos_permitidos = (
        _obtener_campos_permitidos(request)
    )

    detalles = []

    # ======================================
    # SANITIZACIÓN DE ERRORES
    # ======================================

    for error in errores:

        tipo = error.get(
            "type",
            "validation_error",
        )

        ubicacion = error.get(
            "loc",
            (),
        )

        mensaje = VALIDATION_MESSAGES.get(
            tipo,
            "El valor ingresado no es válido.",
        )

        ubicacion_segura = _sanitizar_ubicacion(
            ubicacion=ubicacion,
            tipo=tipo,
            campos_permitidos=campos_permitidos,
        )

        detalles.append({
            "type": tipo,
            "loc": ubicacion_segura,
            "msg": mensaje,
        })

    # ======================================
    # REGISTRO SEGURO
    # ======================================

    logger.warning(
        "Error de validación: "
        "status=422 method=%s path=%s errors=%s",
        request.method,
        _obtener_ruta_segura(request),
        len(detalles),
    )

    # ======================================
    # RESPUESTA SIN DATOS SENSIBLES
    # ======================================

    return JSONResponse(
        status_code=422,
        headers=_obtener_headers_seguridad(),
        content={
            "detail": detalles,
        },
    )

# ==========================================
# MANEJADOR DE EXCEPCIONES HTTP
# ==========================================

async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> Response:

    status_code = exc.status_code

    # ======================================
    # REGISTRO SEGURO
    # ======================================

    log_method = (
        logger.error
        if status_code >= 500
        else logger.warning
    )

    log_method(
        "Error HTTP: "
        "status=%s method=%s path=%s",
        status_code,
        request.method,
        _obtener_ruta_segura(request),
    )

    # ======================================
    # HEADERS DE SEGURIDAD
    # ======================================

    headers = dict(exc.headers or {})

    # Conserva headers propios del protocolo HTTP,
    # como Allow, Retry-After y WWW-Authenticate.
    # Evita duplicar headers de seguridad.

    headers = {
        nombre: valor
        for nombre, valor in headers.items()
        if nombre.lower() not in {
            "cache-control",
            "pragma",
            "content-length",
            "content-type",
        }
    }

    headers.update(
        _obtener_headers_seguridad()
    )

    # ======================================
    # RESPUESTAS SIN CUERPO
    # ======================================

    if (
        status_code < 200
        or status_code in (204, 205, 304)
    ):

        return Response(
            status_code=status_code,
            headers=headers,
        )

    # ======================================
    # MENSAJES SEGUROS
    # ======================================

    if status_code >= 500:

        codigo = "internal_server_error"
        mensaje = "Error interno del sistema"

    else:

        codigo, mensaje = HTTP_ERROR_MESSAGES.get(
            status_code,
            (
                "http_error",
                "No se pudo completar la solicitud.",
            ),
        )

    # ======================================
    # RESPUESTA ESTANDARIZADA
    # ======================================

    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={
            "ok": False,
            "error": {
                "code": codigo,
                "message": mensaje,
            },
        },
    )


# ==========================================
# MANEJADOR DE EXCEPCIONES INESPERADAS
# ==========================================

async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:

    # ======================================
    # REGISTRO SEGURO
    # ======================================

    logger.error(
        "Excepción inesperada: "
        "status=500 type=%s method=%s path=%s",
        type(exc).__name__,
        request.method,
        _obtener_ruta_segura(request),
    )

    # No se registra str(exc), porque podría
    # contener credenciales, consultas SQL
    # o información interna del sistema.

    # ======================================
    # RESPUESTA SEGURA
    # ======================================

    return JSONResponse(
        status_code=500,
        headers=_obtener_headers_seguridad(),
        content={
            "ok": False,
            "error": {
                "code": "internal_server_error",
                "message": "Error interno del sistema",
            },
        },
    )

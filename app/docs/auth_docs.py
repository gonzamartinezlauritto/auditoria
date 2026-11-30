from app.schemas.auth_schema import (
    TokenResponse,
    LogoutResponse,
    ChangePasswordResponse,
)


# ==========================================
# EJEMPLOS
# ==========================================

TOKEN_RESPONSE_EXAMPLE = {
    "access_token": (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    ),
    "token_type": "bearer",
    "session_expires_at": "2026-11-26T03:00:00Z",
    "usuario": {
        "id": 1,
        "username": "operador1",
        "nombre": "Operador Prueba",
        "email": "operador@ejemplo.com",
        "rol": "operador",
    },
}


# ==========================================
# LOGIN
# ==========================================

LOGIN_DOCS = {
    "summary": "Iniciar sesión",
    "description": (
        "Autentica un usuario mediante nombre de usuario "
        "o email y contraseña.\n\n"
        "Genera una sesión con una duración máxima de 14 horas "
        "y un Access Token JWT de hasta 15 minutos.\n\n"
        "El Refresh Token se almacena mediante una cookie "
        "HttpOnly y no se devuelve en el cuerpo de la respuesta.\n\n"
        "Para consumir los endpoints protegidos, enviar:\n\n"
        "`Authorization: Bearer <access_token>`"
    ),
    "response_model": TokenResponse,
    "status_code": 200,
    "responses": {
        200: {
            "description": "Inicio de sesión correcto.",
            "headers": {
                "Set-Cookie": {
                    "description": (
                        "Cookie HttpOnly que contiene "
                        "el Refresh Token."
                    ),
                    "schema": {
                        "type": "string",
                    },
                },
            },
            "content": {
                "application/json": {
                    "example": TOKEN_RESPONSE_EXAMPLE,
                },
            },
        },
        401: {
            "description": (
                "Credenciales inválidas."
            ),
        },
        403: {
            "description": (
                "Usuario inactivo u origen no autorizado."
            ),
        },
        422: {
            "description": (
                "Datos de autenticación inválidos."
            ),
        },
        500: {
            "description": (
                "Error interno durante la autenticación."
            ),
        },
    },
}


# ==========================================
# REFRESH
# ==========================================

REFRESH_DOCS = {
    "summary": "Renovar tokens de autenticación",
    "description": (
        "Genera un nuevo Access Token utilizando el "
        "Refresh Token almacenado en la cookie HttpOnly.\n\n"
        "El Refresh Token anterior queda consumido y se "
        "reemplaza por uno nuevo.\n\n"
        "La renovación no modifica la fecha de expiración "
        "original de la sesión.\n\n"
        "Si se detecta la reutilización de un Refresh Token "
        "consumido, se revoca la sesión completa.\n\n"
        "No requiere un Access Token vigente ni un body."
    ),
    "response_model": TokenResponse,
    "status_code": 200,
    "responses": {
        200: {
            "description": (
                "Tokens renovados correctamente."
            ),
            "headers": {
                "Set-Cookie": {
                    "description": (
                        "Nueva cookie HttpOnly con el "
                        "Refresh Token rotado."
                    ),
                    "schema": {
                        "type": "string",
                    },
                },
            },
            "content": {
                "application/json": {
                    "example": TOKEN_RESPONSE_EXAMPLE,
                },
            },
        },
        401: {
            "description": (
                "Refresh Token inválido, reutilizado "
                "o sesión expirada o revocada."
            ),
        },
        403: {
            "description": (
                "Origen de la solicitud no autorizado."
            ),
        },
        500: {
            "description": (
                "Error interno durante la renovación."
            ),
        },
    },
}


# ==========================================
# LOGOUT
# ==========================================

LOGOUT_DOCS = {
    "summary": "Cerrar sesión",
    "description": (
        "Revoca la sesión asociada al Refresh Token "
        "almacenado en la cookie HttpOnly.\n\n"
        "Elimina la cookie de autenticación del navegador.\n\n"
        "Los Access Tokens asociados a la sesión revocada "
        "dejan de autorizar nuevas solicitudes.\n\n"
        "No requiere un Access Token vigente ni un body.\n\n"
        "La operación es idempotente."
    ),
    "response_model": LogoutResponse,
    "status_code": 200,
    "responses": {
        200: {
            "description": (
                "Sesión cerrada correctamente."
            ),
            "headers": {
                "Set-Cookie": {
                    "description": (
                        "Elimina la cookie HttpOnly "
                        "del Refresh Token."
                    ),
                    "schema": {
                        "type": "string",
                    },
                },
            },
            "content": {
                "application/json": {
                    "example": {
                        "message": (
                            "Sesión cerrada correctamente"
                        ),
                    },
                },
            },
        },
        403: {
            "description": (
                "Origen de la solicitud no autorizado."
            ),
        },
        500: {
            "description": (
                "Error interno durante el cierre de sesión."
            ),
        },
    },
}


# ==========================================
# CHANGE PASSWORD
# ==========================================

CHANGE_PASSWORD_DOCS = {
    "summary": "Cambiar contraseña personal",
    "description": (
        "Permite al usuario autenticado cambiar "
        "su propia contraseña.\n\n"
        "Disponible para cualquier usuario autenticado, "
        "independientemente de su rol.\n\n"
        "Requiere un Access Token vigente y una sesión "
        "activa.\n\n"
        "El usuario se identifica mediante el Access Token. "
        "No se permite especificar un identificador "
        "de usuario en el cuerpo de la solicitud.\n\n"
        "La contraseña actual debe ser correcta y la nueva "
        "contraseña debe ser diferente de la anterior.\n\n"
        "La nueva contraseña se almacena utilizando "
        "el algoritmo de hashing Argon2id.\n\n"
        "La actualización de la contraseña y la revocación "
        "de todas las sesiones del usuario se realizan "
        "dentro de una misma transacción.\n\n"
        "Los Access Tokens y Refresh Tokens asociados "
        "a las sesiones revocadas dejan de ser válidos "
        "para nuevas solicitudes.\n\n"
        "Se elimina la cookie HttpOnly del Refresh Token "
        "del navegador que realiza la solicitud.\n\n"
        "Después de cambiar la contraseña, el usuario "
        "debe iniciar sesión nuevamente."
    ),
    "response_model": ChangePasswordResponse,
    "status_code": 200,
    "responses": {
        200: {
            "description": (
                "Contraseña actualizada correctamente "
                "y sesiones revocadas."
            ),
            "headers": {
                "Set-Cookie": {
                    "description": (
                        "Elimina la cookie HttpOnly "
                        "del Refresh Token."
                    ),
                    "schema": {
                        "type": "string",
                    },
                },
            },
            "content": {
                "application/json": {
                    "example": {
                        "message": (
                            "Contraseña actualizada correctamente."
                        ),
                        "requires_login": True,
                    },
                },
            },
        },
        400: {
            "description": (
                "La contraseña actual es incorrecta."
            ),
            "content": {
                "application/json": {
                    "example": {
                        "ok": False,
                        "error": {
                            "code": "invalid_current_password",
                            "message": (
                                "La contraseña actual es incorrecta"
                            ),
                        },
                    },
                },
            },
        },
        401: {
            "description": (
                "Access Token ausente, inválido o expirado, "
                "o sesión inválida, expirada o revocada."
            ),
            "headers": {
                "WWW-Authenticate": {
                    "description": (
                        "Esquema de autenticación Bearer."
                    ),
                    "schema": {
                        "type": "string",
                    },
                },
            },
        },
        403: {
            "description": (
                "Usuario inactivo u origen de la "
                "solicitud no autorizado."
            ),
        },
        422: {
            "description": (
                "Datos de entrada inválidos, contraseñas "
                "iguales, longitud no permitida, campos "
                "obligatorios ausentes o campos adicionales "
                "no autorizados."
            ),
        },
        500: {
            "description": (
                "Error interno durante el cambio de contraseña."
            ),
        },
    },
}
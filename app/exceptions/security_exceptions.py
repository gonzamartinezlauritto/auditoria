from app.exceptions.base import AppException


# ==========================================
# AUTENTICACIÓN
# ==========================================

class TokenRequeridoError(AppException):
    status_code = 401
    code = "authentication_required"
    message = "Se requiere un token de autenticación válido"


class TokenInvalidoError(AppException):
    status_code = 401
    code = "invalid_token"
    message = "Token inválido o expirado"


class RefreshTokenInvalidoError(AppException):
    status_code = 401
    code = "invalid_refresh_token"
    message = "Refresh token inválido o expirado"


class SesionInvalidaError(AppException):
    status_code = 401
    code = "invalid_session"
    message = "La sesión es inválida o ha expirado"


# ==========================================
# AUTORIZACIÓN
# ==========================================

class PermisoDenegadoError(AppException):
    status_code = 403
    code = "permission_denied"
    message = "No posee permisos para realizar esta operación"


# ==========================================
# PROTECCIÓN ADMINISTRATIVA
# ==========================================

class UltimoAdministradorActivoError(AppException):
    status_code = 409
    code = "last_active_admin"
    message = (
        "No se puede eliminar, desactivar o cambiar "
        "el rol del último administrador activo."
    )


# ==========================================
# CAMBIO DE CONTRASEÑA
# ==========================================

class PasswordActualInvalidaError(AppException):
    status_code = 400
    code = "invalid_current_password"
    message = "La contraseña actual es incorrecta"


class PasswordSinCambiosError(AppException):
    status_code = 422
    code = "password_unchanged"
    message = (
        "La nueva contraseña debe ser diferente "
        "de la contraseña actual"
    )
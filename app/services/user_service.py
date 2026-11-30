from typing import Any, NoReturn
from fastapi import HTTPException

from psycopg2.extensions import connection
from psycopg2.errors import UniqueViolation

from app.constants.roles import OPERADOR, ROLES_VALIDOS
from app.core.logger import logger
from app.core.transaction import transaction
from app.exceptions.base import AppException, InternalServerError
from app.exceptions.security_exceptions import (
    UltimoAdministradorActivoError,
)
from app.exceptions.user_exceptions import (
    EmailDuplicadoError,
    RolInvalidoError,
    UsuarioNoEncontradoError,
    UsernameDuplicadoError,
)

from app.repositories import user_repository, session_repository
from app.security.password import hash_password


# ==========================================
# CONSTANTES
# ==========================================

ROL_ADMIN = "admin"

RESTRICCION_USERNAME = "usuarios_username_key"
RESTRICCION_EMAIL = "usuarios_email_key"


# ==========================================
# FUNCIONES AUXILIARES
# ==========================================

def _obtener_usuario_o_error(
    conn: connection,
    usuario_id: int,
    bloquear: bool = False,
) -> dict[str, Any]:
    """
    Obtiene un usuario o genera una excepción si no existe.

    Permite bloquear el registro cuando se ejecutan
    operaciones de escritura.
    """

    if bloquear:
        usuario = user_repository.find_by_id_for_update(
            conn,
            usuario_id,
        )
    else:
        usuario = user_repository.find_by_id(
            conn,
            usuario_id,
        )

    if not usuario:
        raise UsuarioNoEncontradoError()

    return usuario


def _normalizar_datos_usuario(
    username: str,
    nombre: str,
    email: str,
) -> tuple[str, str, str]:
    """
    Normaliza los datos básicos del usuario.
    """

    return (
        username.strip(),
        nombre.strip(),
        email.lower().strip(),
    )


def _validar_usuario_duplicado(
    conn: connection,
    username: str,
    email: str,
    usuario_id: int | None = None,
) -> None:
    """
    Verifica si el username o email ya están registrados.

    Las restricciones únicas de PostgreSQL constituyen
    la última barrera ante solicitudes concurrentes.
    """

    usuario_username = user_repository.find_by_username(
        conn,
        username,
    )

    if (
        usuario_username
        and usuario_username["id"] != usuario_id
    ):
        raise UsernameDuplicadoError()

    usuario_email = user_repository.find_by_email(
        conn,
        email,
    )

    if (
        usuario_email
        and usuario_email["id"] != usuario_id
    ):
        raise EmailDuplicadoError()


def _manejar_error_usuario_duplicado(
    error: UniqueViolation,
) -> NoReturn:
    """
    Traduce las restricciones únicas de PostgreSQL
    a excepciones específicas de la aplicación.
    """

    restriccion = error.diag.constraint_name

    if restriccion == RESTRICCION_USERNAME:

        logger.warning(
            "Conflicto de unicidad en username"
        )

        raise UsernameDuplicadoError() from error

    if restriccion == RESTRICCION_EMAIL:

        logger.warning(
            "Conflicto de unicidad en email"
        )

        raise EmailDuplicadoError() from error

    logger.error(
        "Violación de restricción única no contemplada: %s",
        restriccion,
    )

    raise InternalServerError(
        "Error interno de integridad de datos"
    ) from error


def _validar_rol(rol: str) -> str:
    """
    Normaliza y valida el rol del usuario.
    """

    rol_normalizado = rol.lower().strip()

    if rol_normalizado not in ROLES_VALIDOS:
        raise RolInvalidoError(
            "Rol inválido. Valores permitidos: "
            f"{', '.join(sorted(ROLES_VALIDOS))}"
        )

    return rol_normalizado


def _revocar_sesiones_por_cambio_rol(
    conn: connection,
    usuario_id: int,
    rol_anterior: str,
    rol_nuevo: str,
) -> int:
    """
    Revoca las sesiones cuando se modifica el rol.

    La revocación se realiza dentro de la misma
    transacción utilizada para actualizar el usuario.
    """

    if rol_anterior == rol_nuevo:
        return 0

    return session_repository.revoke_user_sessions(
        conn=conn,
        usuario_id=usuario_id,
    )


def _validar_proteccion_ultimo_admin(
    conn: connection,
    usuario_actual: dict[str, Any],
    rol_nuevo: str | None = None,
    activo_nuevo: bool | None = None,
    eliminar: bool = False,
) -> None:
    """
    Impide eliminar, desactivar o modificar el rol
    del último administrador activo.

    Requiere haber adquirido previamente el bloqueo
    administrativo y el bloqueo del registro.
    """

    if usuario_actual["rol"] != ROL_ADMIN:
        return

    if not usuario_actual["activo"]:
        return

    pierde_condicion_admin = (
        eliminar
        or (
            rol_nuevo is not None
            and rol_nuevo != ROL_ADMIN
        )
        or activo_nuevo is False
    )

    if not pierde_condicion_admin:
        return

    total_admins = user_repository.count_active_admins(
        conn=conn,
    )

    if total_admins <= 1:

        logger.warning(
            "Operación rechazada sobre el último "
            "administrador activo: usuario_id=%s",
            usuario_actual["id"],
        )

        raise UltimoAdministradorActivoError()


def _persistir_actualizacion_usuario(
    conn: connection,
    usuario_actual: dict[str, Any],
    username: str,
    nombre: str | None,
    email: str,
    rol: str,
) -> tuple[dict[str, Any], int]:
    """
    Centraliza la actualización de usuarios.

    Es utilizada por las operaciones PUT y PATCH.

    Requiere que el bloqueo administrativo y el bloqueo
    del usuario hayan sido adquiridos previamente.
    """

    usuario_id = usuario_actual["id"]

    _validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=usuario_actual,
        rol_nuevo=rol,
    )

    _validar_usuario_duplicado(
        conn=conn,
        username=username,
        email=email,
        usuario_id=usuario_id,
    )

    usuario = user_repository.update_usuario(
        conn=conn,
        usuario_id=usuario_id,
        username=username,
        nombre=nombre,
        email=email,
        rol=rol,
    )

    if not usuario:
        raise UsuarioNoEncontradoError()

    sesiones_revocadas = (
        _revocar_sesiones_por_cambio_rol(
            conn=conn,
            usuario_id=usuario_id,
            rol_anterior=usuario_actual["rol"],
            rol_nuevo=rol,
        )
    )

    return usuario, sesiones_revocadas


def _registrar_cambio_rol(
    usuario_id: int,
    rol_anterior: str,
    rol_nuevo: str,
    sesiones_revocadas: int,
) -> None:
    """
    Registra cambios de rol después del commit.
    """

    if rol_anterior == rol_nuevo:
        return

    logger.info(
        "Rol de usuario modificado: "
        "usuario_id=%s rol_anterior=%s "
        "rol_nuevo=%s sesiones_revocadas=%s",
        usuario_id,
        rol_anterior,
        rol_nuevo,
        sesiones_revocadas,
    )


# ==========================================
# CREACIÓN DE USUARIOS
# ==========================================

def crear_usuario(
    username: str,
    nombre: str,
    email: str,
    password: str,
    rol: str = OPERADOR,
) -> dict[str, Any]:

    username, nombre, email = _normalizar_datos_usuario(
        username,
        nombre,
        email,
    )

    rol = _validar_rol(rol)

    try:
        password_hash = hash_password(password)

        with transaction() as conn:

            if rol == ROL_ADMIN:
                user_repository.lock_admin_users(
                    conn=conn,
                )

            _validar_usuario_duplicado(
                conn=conn,
                username=username,
                email=email,
            )

            usuario = user_repository.insert_usuario(
                conn=conn,
                username=username,
                nombre=nombre,
                email=email,
                password_hash=password_hash,
                rol=rol,
            )

        logger.info(
            "Usuario creado correctamente: usuario_id=%s",
            usuario["id"],
        )

        return usuario

    except (AppException, HTTPException):
        raise

    except UniqueViolation as error:
        _manejar_error_usuario_duplicado(error)

    except Exception as error:

        logger.error(
            "Error inesperado al crear usuario: tipo=%s",
            type(error).__name__,
        )

        raise InternalServerError(
            "Error interno al crear el usuario"
        ) from error


# ==========================================
# CONSULTAS DE USUARIOS
# ==========================================

def listar_usuarios() -> list[dict[str, Any]]:

    try:
        with transaction() as conn:
            return user_repository.find_all(conn)

    except AppException:
        raise

    except Exception as error:

        logger.error(
            "Error inesperado al listar usuarios: tipo=%s",
            type(error).__name__,
        )

        raise InternalServerError(
            "Error interno al listar los usuarios"
        ) from error


def obtener_usuario_por_id(
    usuario_id: int,
) -> dict[str, Any]:

    try:
        with transaction() as conn:

            return _obtener_usuario_o_error(
                conn=conn,
                usuario_id=usuario_id,
            )

    except AppException:
        raise

    except Exception as error:

        logger.error(
            "Error inesperado al obtener usuario: "
            "usuario_id=%s tipo=%s",
            usuario_id,
            type(error).__name__,
        )

        raise InternalServerError(
            "Error interno al obtener el usuario"
        ) from error


# ==========================================
# ACTUALIZACIÓN COMPLETA
# ==========================================

def actualizar_usuario(
    usuario_id: int,
    username: str,
    nombre: str,
    email: str,
    rol: str,
) -> dict[str, Any]:

    username, nombre, email = _normalizar_datos_usuario(
        username,
        nombre,
        email,
    )

    rol = _validar_rol(rol)

    try:
        with transaction() as conn:

            user_repository.lock_admin_users(conn)

            usuario_actual = _obtener_usuario_o_error(
                conn=conn,
                usuario_id=usuario_id,
                bloquear=True,
            )

            usuario, sesiones_revocadas = (
                _persistir_actualizacion_usuario(
                    conn=conn,
                    usuario_actual=usuario_actual,
                    username=username,
                    nombre=nombre,
                    email=email,
                    rol=rol,
                )
            )

        logger.info(
            "Usuario actualizado correctamente: usuario_id=%s",
            usuario_id,
        )

        _registrar_cambio_rol(
            usuario_id=usuario_id,
            rol_anterior=usuario_actual["rol"],
            rol_nuevo=rol,
            sesiones_revocadas=sesiones_revocadas,
        )

        return usuario

    except AppException:
        raise

    except UniqueViolation as error:
        _manejar_error_usuario_duplicado(error)

    except Exception as error:

        logger.error(
            "Error inesperado al actualizar usuario: "
            "usuario_id=%s tipo=%s",
            usuario_id,
            type(error).__name__,
        )

        raise InternalServerError(
            "Error interno al actualizar el usuario"
        ) from error


# ==========================================
# ACTUALIZACIÓN PARCIAL
# ==========================================

def editar_usuario_parcial(
    usuario_id: int,
    username: str | None = None,
    nombre: str | None = None,
    email: str | None = None,
    rol: str | None = None,
) -> dict[str, Any]:

    try:
        with transaction() as conn:

            user_repository.lock_admin_users(conn)

            usuario_actual = _obtener_usuario_o_error(
                conn=conn,
                usuario_id=usuario_id,
                bloquear=True,
            )

            nuevo_username = (
                username.strip()
                if username is not None
                else usuario_actual["username"]
            )

            nuevo_nombre = (
                nombre.strip()
                if nombre is not None
                else usuario_actual["nombre"]
            )

            nuevo_email = (
                email.strip().lower()
                if email is not None
                else usuario_actual["email"]
            )

            nuevo_rol = (
                _validar_rol(rol)
                if rol is not None
                else usuario_actual["rol"]
            )

            usuario, sesiones_revocadas = (
                _persistir_actualizacion_usuario(
                    conn=conn,
                    usuario_actual=usuario_actual,
                    username=nuevo_username,
                    nombre=nuevo_nombre,
                    email=nuevo_email,
                    rol=nuevo_rol,
                )
            )

        logger.info(
            "Usuario editado parcialmente: usuario_id=%s",
            usuario_id,
        )

        _registrar_cambio_rol(
            usuario_id=usuario_id,
            rol_anterior=usuario_actual["rol"],
            rol_nuevo=nuevo_rol,
            sesiones_revocadas=sesiones_revocadas,
        )

        return usuario

    except AppException:
        raise

    except UniqueViolation as error:
        _manejar_error_usuario_duplicado(error)

    except Exception as error:

        logger.error(
            "Error inesperado al editar usuario: "
            "usuario_id=%s tipo=%s",
            usuario_id,
            type(error).__name__,
        )

        raise InternalServerError(
            "Error interno al editar el usuario"
        ) from error


# ==========================================
# CAMBIO DE ESTADO
# ==========================================

def cambiar_estado_usuario(
    usuario_id: int,
    activo: bool,
) -> dict[str, Any]:

    try:
        with transaction() as conn:

            user_repository.lock_admin_users(conn)

            usuario_actual = _obtener_usuario_o_error(
                conn=conn,
                usuario_id=usuario_id,
                bloquear=True,
            )

            _validar_proteccion_ultimo_admin(
                conn=conn,
                usuario_actual=usuario_actual,
                activo_nuevo=activo,
            )

            usuario = user_repository.update_estado(
                conn=conn,
                usuario_id=usuario_id,
                activo=activo,
            )

            if not usuario:
                raise UsuarioNoEncontradoError()

            sesiones_revocadas = 0

            if not activo:

                sesiones_revocadas = (
                    session_repository.revoke_user_sessions(
                        conn=conn,
                        usuario_id=usuario_id,
                    )
                )

        logger.info(
            "Estado de usuario actualizado: "
            "usuario_id=%s estado_anterior=%s "
            "estado_nuevo=%s sesiones_revocadas=%s",
            usuario_id,
            usuario_actual["activo"],
            activo,
            sesiones_revocadas,
        )

        return usuario

    except AppException:
        raise

    except Exception as error:

        logger.error(
            "Error inesperado al modificar estado: "
            "usuario_id=%s tipo=%s",
            usuario_id,
            type(error).__name__,
        )

        raise InternalServerError(
            "Error interno al modificar el estado del usuario"
        ) from error


# ==========================================
# ELIMINACIÓN DE USUARIOS
# ==========================================

def eliminar_usuario(
    usuario_id: int,
) -> dict[str, Any]:

    try:
        with transaction() as conn:

            user_repository.lock_admin_users(conn)

            usuario_actual = _obtener_usuario_o_error(
                conn=conn,
                usuario_id=usuario_id,
                bloquear=True,
            )

            _validar_proteccion_ultimo_admin(
                conn=conn,
                usuario_actual=usuario_actual,
                eliminar=True,
            )

            # PostgreSQL elimina las sesiones asociadas
            # mediante ON DELETE CASCADE.
            usuario_eliminado = (
                user_repository.delete_usuario(
                    conn=conn,
                    usuario_id=usuario_id,
                )
            )

            if not usuario_eliminado:
                raise UsuarioNoEncontradoError()

        logger.info(
            "Usuario eliminado correctamente: "
            "usuario_id=%s rol=%s activo=%s",
            usuario_id,
            usuario_actual["rol"],
            usuario_actual["activo"],
        )

        return {
            "message": "Usuario eliminado correctamente",
        }

    except AppException:
        raise

    except Exception as error:

        logger.error(
            "Error inesperado al eliminar usuario: "
            "usuario_id=%s tipo=%s",
            usuario_id,
            type(error).__name__,
        )

        raise InternalServerError(
            "Error interno al eliminar el usuario"
        ) from error
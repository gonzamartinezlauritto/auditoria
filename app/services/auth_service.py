from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4
from secrets import token_urlsafe

from psycopg2.extensions import connection

from app.config import REFRESH_TOKEN_EXPIRE_HOURS
from app.core.logger import logger
from app.core.transaction import transaction

from app.exceptions.base import InternalServerError

from app.exceptions.security_exceptions import (
    TokenInvalidoError,
    RefreshTokenInvalidoError,
    SesionInvalidaError,
    PasswordActualInvalidaError,
    PasswordSinCambiosError,
)

from app.exceptions.user_exceptions import (
    CredencialesInvalidasError,
    UsuarioInactivoError,
)

from app.repositories import (
    user_repository,
    session_repository,
)

from app.security.jwt import create_access_token

from app.security.password import (
    hash_password,
    verify_password,
)

from app.security.refresh_token import (
    generate_refresh_token,
    hash_refresh_token,
)


# ==========================================
# PROTECCIÓN CONTRA ENUMERACIÓN DE USUARIOS
# ==========================================

DUMMY_PASSWORD_HASH = hash_password(
    token_urlsafe(32)
)


# ==========================================
# FUNCIONES AUXILIARES
# ==========================================

def _serializar_usuario(
    usuario: dict[str, Any],
) -> dict[str, Any]:

    return {
        "id": usuario["id"],
        "username": usuario["username"],
        "nombre": usuario["nombre"],
        "email": usuario["email"],
        "rol": usuario["rol"],
    }


def _generar_tokens(
    conn: connection,
    usuario: dict[str, Any],
    session_id: UUID,
    session_expires_at: datetime,
) -> dict[str, Any]:

    access_token = create_access_token(
        data={
            "sub": usuario["username"],
            "user_id": usuario["id"],
            "rol": usuario["rol"],
        },
        session_id=session_id,
        session_expires_at=session_expires_at,
    )

    refresh_token = generate_refresh_token()

    session_repository.create_refresh_token(
        conn=conn,
        token_id=uuid4(),
        session_id=session_id,
        token_hash=hash_refresh_token(refresh_token),
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "session_expires_at": session_expires_at,
        "usuario": _serializar_usuario(usuario),
    }


def _bloquear_contexto_refresh(
    conn: connection,
    token_hash: str,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
] | None:

    token_inicial = (
        session_repository.find_refresh_token_by_hash(
            conn=conn,
            token_hash=token_hash,
        )
    )

    if not token_inicial:
        return None

    session_id = UUID(
        str(token_inicial["sesion_id"])
    )

    sesion_inicial = session_repository.find_session_by_id(
        conn=conn,
        session_id=session_id,
    )

    if not sesion_inicial:
        return None

    # Primero bloqueamos al usuario.
    usuario = user_repository.find_by_id_for_update(
        conn=conn,
        usuario_id=sesion_inicial["usuario_id"],
    )

    if not usuario:
        return None

    # Después bloqueamos la sesión.
    sesion = session_repository.lock_session(
        conn=conn,
        session_id=session_id,
    )

    if not sesion:
        return None

    if sesion["usuario_id"] != usuario["id"]:
        return None

    # Volvemos a consultar el token después
    # de adquirir los bloqueos.
    refresh_token = (
        session_repository.find_refresh_token_by_hash(
            conn=conn,
            token_hash=token_hash,
        )
    )

    if not refresh_token:
        return None

    if UUID(str(refresh_token["sesion_id"])) != session_id:
        return None

    return usuario, sesion, refresh_token



# ==========================================
# LOGIN
# ==========================================

def login(
    usuario: str,
    password: str,
) -> dict[str, Any]:
    """
    Autentica al usuario y genera una nueva sesión.

    Utiliza un hash ficticio cuando el usuario
    no existe para reducir diferencias temporales
    durante intentos de autenticación inválidos.

    Mantiene los bloqueos transaccionales para
    evitar inconsistencias concurrentes.
    """

    usuario_normalizado = usuario.strip()

    with transaction() as conn:

        user = (
            user_repository.find_by_username_or_email_for_update(
                conn=conn,
                usuario=usuario_normalizado,
            )
        )

        # Seleccionar el hash real o ficticio.
        hash_a_verificar = (
            user["password_hash"]
            if user
            else DUMMY_PASSWORD_HASH
        )

        # Ejecutar la verificación independientemente
        # de que el usuario exista o no.
        password_correcta = verify_password(
            plain_password=password,
            hashed_password=hash_a_verificar,
        )

        # Un usuario inexistente nunca puede
        # autenticarse, aunque la verificación
        # ficticia devolviera True.
        if not user or not password_correcta:

            raise CredencialesInvalidasError()

        # Verificar el estado únicamente después
        # de validar las credenciales.
        if not user["activo"]:

            raise UsuarioInactivoError()

        # Crear una nueva sesión.
        session_id = uuid4()

        session_expires_at = (
            datetime.now(timezone.utc)
            + timedelta(
                hours=REFRESH_TOKEN_EXPIRE_HOURS
            )
        )

        sesion = session_repository.create_session(
            conn=conn,
            session_id=session_id,
            usuario_id=user["id"],
            expires_at=session_expires_at,
        )

        # Generar access token y refresh token.
        tokens = _generar_tokens(
            conn=conn,
            usuario=user,
            session_id=session_id,
            session_expires_at=sesion["expires_at"],
        )

    # Registrar el login después del commit.
    logger.info(
        "Login exitoso: usuario_id=%s sesion_id=%s",
        user["id"],
        session_id,
    )

    return tokens


# ==========================================
# REFRESH TOKEN
# ==========================================

def refresh(
    refresh_token: str,
) -> dict[str, Any]:

    if not refresh_token or len(refresh_token) > 4096:
        raise RefreshTokenInvalidoError()

    token_hash = hash_refresh_token(refresh_token)

    token_reutilizado = False
    tokens = None

    with transaction() as conn:

        contexto = _bloquear_contexto_refresh(
            conn=conn,
            token_hash=token_hash,
        )

        if not contexto:
            raise RefreshTokenInvalidoError()

        usuario, sesion, token_actual = contexto

        session_id = UUID(str(sesion["id"]))

        if not usuario["activo"]:
            raise RefreshTokenInvalidoError()

        sesion_activa = session_repository.find_active_session(
            conn=conn,
            session_id=session_id,
            usuario_id=usuario["id"],
        )

        if not sesion_activa:
            raise RefreshTokenInvalidoError()

        # Detectar reutilización de un token consumido.
        if token_actual["used_at"] is not None:

            session_repository.revoke_session(
                conn=conn,
                session_id=session_id,
            )

            token_reutilizado = True

        else:

            token_consumido = (
                session_repository.consume_refresh_token(
                    conn=conn,
                    token_id=UUID(str(token_actual["id"])),
                    session_id=session_id,
                )
            )

            if not token_consumido:

                session_repository.revoke_session(
                    conn=conn,
                    session_id=session_id,
                )

                token_reutilizado = True

            else:

                sesion_actualizada = (
                    session_repository.touch_session(
                        conn=conn,
                        session_id=session_id,
                    )
                )

                if not sesion_actualizada:
                    raise RefreshTokenInvalidoError()

                tokens = _generar_tokens(
                    conn=conn,
                    usuario=usuario,
                    session_id=session_id,
                    session_expires_at=sesion["expires_at"],
                )

    # IMPORTANTE:
    # La excepción se genera después del COMMIT.
    # De lo contrario, la revocación se revertiría.

    if token_reutilizado:

        logger.warning(
            "Reutilización de refresh token detectada: "
            "usuario_id=%s sesion_id=%s",
            usuario["id"],
            session_id,
        )

        raise RefreshTokenInvalidoError()

    if tokens is None:
        raise RefreshTokenInvalidoError()

    logger.info(
        "Refresh exitoso: usuario_id=%s sesion_id=%s",
        usuario["id"],
        session_id,
    )

    return tokens


# ==========================================
# LOGOUT
# ==========================================

def logout(
    refresh_token: str | None,
) -> dict[str, Any]:

    respuesta = {
        "message": "Sesión cerrada correctamente",
    }

    if not refresh_token or len(refresh_token) > 4096:
        return respuesta

    token_hash = hash_refresh_token(refresh_token)

    with transaction() as conn:

        contexto = _bloquear_contexto_refresh(
            conn=conn,
            token_hash=token_hash,
        )

        if not contexto:
            return respuesta

        usuario, sesion, _ = contexto

        session_id = UUID(str(sesion["id"]))

        sesion_revocada = session_repository.revoke_session(
            conn=conn,
            session_id=session_id,
        )

    if sesion_revocada:

        logger.info(
            "Logout exitoso: usuario_id=%s sesion_id=%s",
            usuario["id"],
            session_id,
        )

    return respuesta


# ==========================================
# CAMBIO DE CONTRASEÑA PERSONAL
# ==========================================

def change_password(
    usuario_id: int,
    session_id: UUID,
    current_password: str,
    new_password: str,
) -> dict[str, Any]:
    """
    Permite al usuario autenticado cambiar su propia
    contraseña.

    Verifica las credenciales actuales y revoca todas
    las sesiones dentro de una única transacción.
    """

    with transaction() as conn:

        # 1. Bloquear al usuario y obtener su hash.
        usuario = (
            user_repository.find_auth_by_id_for_update(
                conn=conn,
                usuario_id=usuario_id,
            )
        )

        if not usuario:
            raise TokenInvalidoError(
                "El usuario asociado al token ya no existe"
            )

        if not usuario["activo"]:
            raise UsuarioInactivoError()

        # 2. Bloquear la sesión respetando el mismo
        # orden de bloqueos utilizado en Refresh.
        sesion = session_repository.lock_session(
            conn=conn,
            session_id=session_id,
        )

        if not sesion:
            raise SesionInvalidaError()

        if sesion["usuario_id"] != usuario_id:
            raise SesionInvalidaError()

        # 3. Comprobar que la sesión siga vigente.
        sesion_activa = session_repository.find_active_session(
            conn=conn,
            session_id=session_id,
            usuario_id=usuario_id,
        )

        if not sesion_activa:
            raise SesionInvalidaError()

        # 4. Verificar la contraseña actual.
        if not verify_password(
            plain_password=current_password,
            hashed_password=usuario["password_hash"],
        ):
            raise PasswordActualInvalidaError()

        # 5. Evitar reutilizar la contraseña actual.
        if current_password == new_password:
            raise PasswordSinCambiosError()

        # 6. Generar el nuevo hash.
        nuevo_hash = hash_password(new_password)

        # 7. Actualizar la contraseña.
        usuario_actualizado = user_repository.update_password(
            conn=conn,
            usuario_id=usuario_id,
            password_hash=nuevo_hash,
        )

        if not usuario_actualizado:
            raise InternalServerError()

        # 8. Revocar todas las sesiones del usuario.
        sesiones_revocadas = (
            session_repository.revoke_user_sessions(
                conn=conn,
                usuario_id=usuario_id,
            )
        )

        # La sesión actual también debe quedar revocada.
        if sesiones_revocadas < 1:
            raise InternalServerError()

    # El cambio y las revocaciones ya fueron confirmados.
    logger.info(
        "Cambio de contraseña exitoso: "
        "usuario_id=%s sesiones_revocadas=%s",
        usuario_id,
        sesiones_revocadas,
    )

    return {
        "message": "Contraseña actualizada correctamente.",
        "requires_login": True,
    }


# ==========================================
# VALIDACIÓN DE USUARIO Y SESIÓN
# ==========================================

def obtener_usuario_autenticado(
    usuario_id: int,
    session_id: UUID,
) -> dict[str, Any]:

    with transaction() as conn:

        # Verificar existencia del usuario.
        usuario = user_repository.find_by_id(
            conn=conn,
            usuario_id=usuario_id,
        )

        if not usuario:
            raise TokenInvalidoError(
                "El usuario asociado al token ya no existe"
            )

        # Verificar existencia y vigencia de la sesión.
        sesion = session_repository.find_active_session(
            conn=conn,
            session_id=session_id,
            usuario_id=usuario_id,
        )

        if not sesion:
            raise SesionInvalidaError()

        # Verificar que el usuario continúe activo.
        if not usuario["activo"]:
            raise UsuarioInactivoError()

        return usuario

import os

from app.config import INITIAL_ADMIN_ENABLED
from app.constants.roles import ADMIN
from app.core.logger import logger
from app.core.transaction import transaction
from app.repositories import user_repository
from app.schemas.user_schema import CrearUsuarioRequest
from app.security.password import hash_password


def crear_admin_inicial() -> None:

    if not INITIAL_ADMIN_ENABLED:

        logger.info(
            "Bootstrap de administrador deshabilitado"
        )

        return

    username = os.getenv(
        "INITIAL_ADMIN_USERNAME", ""
    ).strip()

    nombre = os.getenv(
        "INITIAL_ADMIN_NAME", ""
    ).strip()

    email = os.getenv(
        "INITIAL_ADMIN_EMAIL", ""
    ).strip().lower()

    password = os.getenv(
        "INITIAL_ADMIN_PASSWORD", ""
    )

    if not all(
        (username, nombre, email, password)
    ):
        raise RuntimeError(
            "Bootstrap habilitado sin completar "
            "las variables INITIAL_ADMIN_*"
        )

    try:

        datos = CrearUsuarioRequest(
            username=username,
            nombre=nombre,
            email=email,
            password=password,
            rol=ADMIN,
        )

    except ValueError:

        raise RuntimeError(
            "Configuración del administrador inicial inválida"
        ) from None

    with transaction() as conn:

        user_repository.lock_admin_users(
            conn=conn
        )

        administradores_activos = (
            user_repository.count_active_admins(
                conn=conn
            )
        )

        if administradores_activos > 0:

            logger.info(
                "Bootstrap omitido: ya existen "
                "administradores activos"
            )

            return

        usuario_username = (
            user_repository.find_by_username(
                conn=conn,
                username=datos.username,
            )
        )

        usuario_email = (
            user_repository.find_by_email(
                conn=conn,
                email=datos.email,
            )
        )

        if usuario_username or usuario_email:

            raise RuntimeError(
                "Conflicto de identidad durante "
                "el bootstrap del administrador"
            )

        password_hash = hash_password(
            datos.password.get_secret_value()
        )

        usuario = user_repository.insert_usuario(
            conn=conn,
            username=datos.username,
            nombre=datos.nombre,
            email=datos.email,
            password_hash=password_hash,
            rol=ADMIN,
        )

        if not usuario:

            raise RuntimeError(
                "No se pudo crear el administrador inicial"
            )

    logger.info(
        "Administrador inicial creado: id=%s",
        usuario["id"],
    )
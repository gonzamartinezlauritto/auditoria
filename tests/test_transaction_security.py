
import importlib

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from app.core.transaction import transaction

from app.exceptions.base import InternalServerError

from app.exceptions.security_exceptions import (
    RefreshTokenInvalidoError,
)

from app.repositories import (
    session_repository,
    user_repository,
)

from app.security.jwt import decode_access_token

from app.security.refresh_token import (
    hash_refresh_token,
)

from app.services import (
    auth_service,
    user_service,
)


transaction_module = importlib.import_module(
    "app.core.transaction"
)


# ==========================================
# CONSTANTES
# ==========================================

PASSWORD = "PytestTransaction123!"

NEW_PASSWORD = "PytestTransaction456!"

ERROR_MESSAGE = "Fallo transaccional simulado"


class SimulatedTransactionError(RuntimeError):
    pass


# ==========================================
# HELPERS
# ==========================================

def provocar_fallo(*args, **kwargs):

    raise SimulatedTransactionError(
        ERROR_MESSAGE
    )


def fallar_despues_de_ejecutar(
    funcion_original,
):

    def wrapper(*args, **kwargs):

        funcion_original(
            *args,
            **kwargs,
        )

        raise SimulatedTransactionError(
            ERROR_MESSAGE
        )

    return wrapper


def obtener_session_id(tokens):

    payload = decode_access_token(
        tokens["access_token"]
    )

    return UUID(payload["sid"])


def obtener_estado_usuario(usuario_id):

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT
                    id,
                    username,
                    nombre,
                    email,
                    password_hash,
                    rol,
                    activo,
                    created_at,
                    updated_at
                FROM public.usuarios
                WHERE id = %s
                """,
                (usuario_id,),
            )

            usuario = cur.fetchone()

            cur.execute(
                """
                SELECT
                    id,
                    usuario_id,
                    created_at,
                    expires_at,
                    revoked_at,
                    updated_at
                FROM public.sesiones_usuario
                WHERE usuario_id = %s
                ORDER BY id
                """,
                (usuario_id,),
            )

            sesiones = cur.fetchall()

            cur.execute(
                """
                SELECT
                    rt.id,
                    rt.sesion_id,
                    rt.token_hash,
                    rt.created_at,
                    rt.used_at
                FROM public.refresh_tokens rt
                INNER JOIN public.sesiones_usuario s
                    ON s.id = rt.sesion_id
                WHERE s.usuario_id = %s
                ORDER BY rt.id
                """,
                (usuario_id,),
            )

            refresh_tokens = cur.fetchall()

    return {
        "usuario": usuario,
        "sesiones": sesiones,
        "refresh_tokens": refresh_tokens,
    }


def verificar_estado_sin_cambios(
    usuario_id,
    estado_anterior,
):

    estado_actual = obtener_estado_usuario(
        usuario_id
    )

    assert (
        estado_actual["usuario"]
        == estado_anterior["usuario"]
    ), "El usuario fue modificado"

    assert (
        estado_actual["sesiones"]
        == estado_anterior["sesiones"]
    ), "Las sesiones fueron modificadas"

    assert (
        estado_actual["refresh_tokens"]
        == estado_anterior["refresh_tokens"]
    ), "Los refresh tokens fueron modificados"


def verificar_sesion_activa(
    usuario_id,
    session_id,
):

    with transaction() as conn:

        sesion = (
            session_repository.find_active_session(
                conn=conn,
                session_id=session_id,
                usuario_id=usuario_id,
            )
        )

    assert sesion is not None


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture
def usuario_temporal():

    identificador = uuid4().hex

    username = (
        f"pytest_tx_{identificador}"
    )

    email = (
        f"{username}@example.com"
    )

    usuario = user_service.crear_usuario(
        username=username,
        nombre="Usuario temporal transacciones",
        email=email,
        password=PASSWORD,
        rol="operador",
    )

    try:

        yield usuario

    finally:

        # Eliminar exclusivamente el usuario
        # temporal creado por esta prueba.

        with transaction() as conn:

            with conn.cursor() as cur:

                cur.execute(
                    """
                    DELETE FROM public.usuarios
                    WHERE id = %s
                      AND username = %s
                    """,
                    (
                        usuario["id"],
                        username,
                    ),
                )


@pytest.fixture
def sesion_temporal(usuario_temporal):

    tokens = auth_service.login(
        usuario=usuario_temporal["username"],
        password=PASSWORD,
    )

    return {
        "usuario": usuario_temporal,
        "tokens": tokens,
        "session_id": obtener_session_id(
            tokens
        ),
    }



# ==========================================
# 1. ADMINISTRADOR DE TRANSACCIONES
# ==========================================

@pytest.fixture
def conexion_simulada(monkeypatch):

    conn = Mock()

    conn.autocommit = False

    monkeypatch.setattr(
        transaction_module,
        "get_connection",
        lambda: conn,
    )

    return conn


# ==========================================
# COMMIT Y ROLLBACK
# ==========================================

def test_transaction_commits_on_success(
    conexion_simulada,
):

    conn = conexion_simulada

    with transaction() as connection:

        assert connection is conn

    conn.commit.assert_called_once_with()

    conn.rollback.assert_not_called()

    conn.close.assert_called_once_with()


def test_transaction_rolls_back_on_error(
    conexion_simulada,
):

    conn = conexion_simulada

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction():

            provocar_fallo()

    conn.commit.assert_not_called()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


def test_transaction_rolls_back_on_commit_failure(
    conexion_simulada,
):

    conn = conexion_simulada

    original_error = SimulatedTransactionError(
        ERROR_MESSAGE
    )

    conn.commit.side_effect = original_error

    with pytest.raises(
        SimulatedTransactionError
    ) as error:

        with transaction():

            pass

    assert error.value is original_error

    conn.commit.assert_called_once_with()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


def test_transaction_preserves_original_exception(
    conexion_simulada,
):

    conn = conexion_simulada

    original_error = SimulatedTransactionError(
        ERROR_MESSAGE
    )

    with pytest.raises(
        SimulatedTransactionError
    ) as error:

        with transaction():

            raise original_error

    assert error.value is original_error

    conn.commit.assert_not_called()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


# ==========================================
# ERRORES DURANTE ROLLBACK
# ==========================================

def test_transaction_closes_if_rollback_fails(
    conexion_simulada,
):

    conn = conexion_simulada

    conn.rollback.side_effect = RuntimeError(
        "Fallo simulado durante rollback"
    )

    original_error = SimulatedTransactionError(
        ERROR_MESSAGE
    )

    with pytest.raises(
        SimulatedTransactionError
    ) as error:

        with transaction():

            raise original_error

    assert error.value is original_error

    conn.commit.assert_not_called()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


def test_transaction_preserves_commit_error_if_rollback_fails(
    conexion_simulada,
):

    conn = conexion_simulada

    original_error = SimulatedTransactionError(
        "Fallo durante commit"
    )

    conn.commit.side_effect = original_error

    conn.rollback.side_effect = RuntimeError(
        "Fallo durante rollback"
    )

    with pytest.raises(
        SimulatedTransactionError
    ) as error:

        with transaction():

            pass

    assert error.value is original_error

    conn.commit.assert_called_once_with()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


# ==========================================
# ERRORES DURANTE CIERRE
# ==========================================

def test_transaction_close_failure_after_commit(
    conexion_simulada,
):

    conn = conexion_simulada

    conn.close.side_effect = RuntimeError(
        "Fallo durante cierre"
    )

    with transaction():

        pass

    conn.commit.assert_called_once_with()

    conn.rollback.assert_not_called()

    conn.close.assert_called_once_with()


def test_transaction_close_failure_preserves_original_error(
    conexion_simulada,
):

    conn = conexion_simulada

    conn.close.side_effect = RuntimeError(
        "Fallo durante cierre"
    )

    original_error = SimulatedTransactionError(
        ERROR_MESSAGE
    )

    with pytest.raises(
        SimulatedTransactionError
    ) as error:

        with transaction():

            raise original_error

    assert error.value is original_error

    conn.commit.assert_not_called()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


def test_transaction_preserves_error_if_all_cleanup_fails(
    conexion_simulada,
):

    conn = conexion_simulada

    conn.rollback.side_effect = RuntimeError(
        "Fallo durante rollback"
    )

    conn.close.side_effect = RuntimeError(
        "Fallo durante cierre"
    )

    original_error = SimulatedTransactionError(
        ERROR_MESSAGE
    )

    with pytest.raises(
        SimulatedTransactionError
    ) as error:

        with transaction():

            raise original_error

    assert error.value is original_error

    conn.commit.assert_not_called()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


# ==========================================
# PROTECCIÓN CONTRA AUTOCOMMIT
# ==========================================

def test_transaction_rejects_autocommit(
    conexion_simulada,
):

    conn = conexion_simulada

    conn.autocommit = True

    operacion = Mock()

    with pytest.raises(
        RuntimeError,
        match="autocommit desactivado",
    ):

        with transaction():

            operacion()

    operacion.assert_not_called()

    conn.commit.assert_not_called()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


# ==========================================
# INTERRUPCIONES DEL PROCESO
# ==========================================

@pytest.mark.parametrize(
    "exception_class",
    [
        KeyboardInterrupt,
        SystemExit,
        GeneratorExit,
    ],
)
def test_transaction_rolls_back_on_base_exception(
    conexion_simulada,
    exception_class,
):

    conn = conexion_simulada

    original_error = exception_class()

    with pytest.raises(
        exception_class
    ) as error:

        with transaction():

            raise original_error

    assert error.value is original_error

    conn.commit.assert_not_called()

    conn.rollback.assert_called_once_with()

    conn.close.assert_called_once_with()


# ==========================================
# ERRORES DE CONEXIÓN
# ==========================================

def test_transaction_connection_failure(
    monkeypatch,
):

    original_error = SimulatedTransactionError(
        "No se pudo conectar a PostgreSQL"
    )

    get_connection_mock = Mock(
        side_effect=original_error
    )

    monkeypatch.setattr(
        transaction_module,
        "get_connection",
        get_connection_mock,
    )

    operacion = Mock()

    with pytest.raises(
        SimulatedTransactionError
    ) as error:

        with transaction():

            operacion()

    assert error.value is original_error

    get_connection_mock.assert_called_once_with()

    operacion.assert_not_called()


# ==========================================
# ORDEN DE EJECUCIÓN
# ==========================================

def test_transaction_success_execution_order(
    conexion_simulada,
):

    conn = conexion_simulada

    eventos = []

    conn.commit.side_effect = (
        lambda: eventos.append("commit")
    )

    conn.close.side_effect = (
        lambda: eventos.append("close")
    )

    with transaction():

        eventos.append("operation")

    assert eventos == [
        "operation",
        "commit",
        "close",
    ]


def test_transaction_failure_execution_order(
    conexion_simulada,
):

    conn = conexion_simulada

    eventos = []

    conn.rollback.side_effect = (
        lambda: eventos.append("rollback")
    )

    conn.close.side_effect = (
        lambda: eventos.append("close")
    )

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction():

            eventos.append("operation")

            provocar_fallo()

    assert eventos == [
        "operation",
        "rollback",
        "close",
    ]


# ==========================================
# SEGURIDAD DE LOGS
# ==========================================

@pytest.mark.parametrize(
    "metodo,mensaje_esperado",
    [
        (
            "rollback",
            "Error durante rollback: tipo=%s",
        ),
        (
            "close",
            "Error al cerrar conexión: tipo=%s",
        ),
    ],
)
def test_transaction_cleanup_logs_are_sanitized(
    conexion_simulada,
    monkeypatch,
    metodo,
    mensaje_esperado,
):

    conn = conexion_simulada

    dato_sensible = (
        "PYTEST_SECRET_DATABASE_PASSWORD"
    )

    getattr(conn, metodo).side_effect = (
        RuntimeError(dato_sensible)
    )

    logger_mock = Mock()

    monkeypatch.setattr(
        transaction_module,
        "logger",
        logger_mock,
    )

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction():

            provocar_fallo()

    logger_mock.error.assert_called_once_with(
        mensaje_esperado,
        "RuntimeError",
    )

    assert dato_sensible not in str(
        logger_mock.mock_calls
    )

    conn.close.assert_called_once_with()


# ==========================================
# CONEXIONES INDEPENDIENTES
# ==========================================

def test_transactions_use_independent_connections(
    monkeypatch,
):

    primera_conexion = Mock()

    primera_conexion.autocommit = False

    segunda_conexion = Mock()

    segunda_conexion.autocommit = False

    get_connection_mock = Mock(
        side_effect=[
            primera_conexion,
            segunda_conexion,
        ]
    )

    monkeypatch.setattr(
        transaction_module,
        "get_connection",
        get_connection_mock,
    )

    with transaction() as conn:

        assert conn is primera_conexion

    with transaction() as conn:

        assert conn is segunda_conexion

    assert get_connection_mock.call_count == 2

    primera_conexion.commit.assert_called_once_with()

    primera_conexion.close.assert_called_once_with()

    segunda_conexion.commit.assert_called_once_with()

    segunda_conexion.close.assert_called_once_with()

    primera_conexion.rollback.assert_not_called()

    segunda_conexion.rollback.assert_not_called()


# ==========================================
# 2. TRANSACCIONES REALES EN POSTGRESQL
# ==========================================

def test_database_commit_persists_changes(
    usuario_temporal,
):

    usuario_id = usuario_temporal["id"]

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                UPDATE public.usuarios
                SET nombre = %s
                WHERE id = %s
                """,
                (
                    "Nombre confirmado",
                    usuario_id,
                ),
            )

            assert cur.rowcount == 1

    with transaction() as conn:

        usuario = user_repository.find_by_id(
            conn=conn,
            usuario_id=usuario_id,
        )

    assert usuario["nombre"] == (
        "Nombre confirmado"
    )


def test_database_rollback_restores_changes(
    usuario_temporal,
):

    usuario_id = usuario_temporal["id"]

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction() as conn:

            with conn.cursor() as cur:

                cur.execute(
                    """
                    UPDATE public.usuarios
                    SET nombre = %s
                    WHERE id = %s
                    """,
                    (
                        "Nombre no confirmado",
                        usuario_id,
                    ),
                )

                assert cur.rowcount == 1

            provocar_fallo()

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


def test_database_sql_error_rolls_back_changes(
    usuario_temporal,
):

    from psycopg2.errors import DivisionByZero

    usuario_id = usuario_temporal["id"]

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with pytest.raises(DivisionByZero):

        with transaction() as conn:

            with conn.cursor() as cur:

                cur.execute(
                    """
                    UPDATE public.usuarios
                    SET nombre = %s
                    WHERE id = %s
                    """,
                    (
                        "Cambio antes del error SQL",
                        usuario_id,
                    ),
                )

                assert cur.rowcount == 1

                cur.execute("SELECT 1 / 0")

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


# ==========================================
# 3. ROLLBACK DURANTE LOGIN
# ==========================================

@pytest.mark.parametrize(
    "funcion",
    [
        "create_access_token",
        "generate_refresh_token",
        "hash_refresh_token",
    ],
)
def test_login_rolls_back_if_token_generation_fails(
    usuario_temporal,
    monkeypatch,
    funcion,
):

    usuario_id = usuario_temporal["id"]

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with monkeypatch.context() as patch:

        patch.setattr(
            auth_service,
            funcion,
            provocar_fallo,
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.login(
                usuario=usuario_temporal["username"],
                password=PASSWORD,
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


@pytest.mark.parametrize(
    "funcion",
    [
        "create_session",
        "create_refresh_token",
    ],
)
def test_login_rolls_back_after_repository_write(
    usuario_temporal,
    monkeypatch,
    funcion,
):

    usuario_id = usuario_temporal["id"]

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    original = getattr(
        session_repository,
        funcion,
    )

    with monkeypatch.context() as patch:

        patch.setattr(
            session_repository,
            funcion,
            fallar_despues_de_ejecutar(
                original
            ),
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.login(
                usuario=usuario_temporal["username"],
                password=PASSWORD,
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


def test_login_can_succeed_after_rollback(
    usuario_temporal,
    monkeypatch,
):

    with monkeypatch.context() as patch:

        patch.setattr(
            auth_service,
            "create_access_token",
            provocar_fallo,
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.login(
                usuario=usuario_temporal["username"],
                password=PASSWORD,
            )

    tokens = auth_service.login(
        usuario=usuario_temporal["username"],
        password=PASSWORD,
    )

    verificar_sesion_activa(
        usuario_temporal["id"],
        obtener_session_id(tokens),
    )


# ==========================================
# 4. ROLLBACK DURANTE REFRESH
# ==========================================

@pytest.mark.parametrize(
    "funcion",
    [
        "consume_refresh_token",
        "touch_session",
        "create_refresh_token",
    ],
)
def test_refresh_rolls_back_after_repository_write(
    sesion_temporal,
    monkeypatch,
    funcion,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    refresh_token = (
        sesion_temporal["tokens"]["refresh_token"]
    )

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    original = getattr(
        session_repository,
        funcion,
    )

    with monkeypatch.context() as patch:

        patch.setattr(
            session_repository,
            funcion,
            fallar_despues_de_ejecutar(
                original
            ),
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.refresh(
                refresh_token
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


@pytest.mark.parametrize(
    "funcion",
    [
        "create_access_token",
        "generate_refresh_token",
    ],
)
def test_refresh_rolls_back_if_token_generation_fails(
    sesion_temporal,
    monkeypatch,
    funcion,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    refresh_token = (
        sesion_temporal["tokens"]["refresh_token"]
    )

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with monkeypatch.context() as patch:

        patch.setattr(
            auth_service,
            funcion,
            provocar_fallo,
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.refresh(
                refresh_token
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


def test_refresh_token_remains_usable_after_rollback(
    sesion_temporal,
    monkeypatch,
):

    refresh_token = (
        sesion_temporal["tokens"]["refresh_token"]
    )

    with monkeypatch.context() as patch:

        patch.setattr(
            auth_service,
            "create_access_token",
            provocar_fallo,
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.refresh(
                refresh_token
            )

    tokens = auth_service.refresh(
        refresh_token
    )

    assert tokens["refresh_token"] != (
        refresh_token
    )

    assert obtener_session_id(tokens) == (
        sesion_temporal["session_id"]
    )


def test_refresh_reuse_revocation_is_committed(
    sesion_temporal,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    session_id = (
        sesion_temporal["session_id"]
    )

    refresh_token = (
        sesion_temporal["tokens"]["refresh_token"]
    )

    nuevos_tokens = auth_service.refresh(
        refresh_token
    )

    with pytest.raises(
        RefreshTokenInvalidoError
    ):

        auth_service.refresh(
            refresh_token
        )

    with transaction() as conn:

        sesion = (
            session_repository.find_session_by_id(
                conn=conn,
                session_id=session_id,
            )
        )

        sesion_activa = (
            session_repository.find_active_session(
                conn=conn,
                session_id=session_id,
                usuario_id=usuario_id,
            )
        )

    assert sesion["revoked_at"] is not None

    assert sesion_activa is None

    with pytest.raises(
        RefreshTokenInvalidoError
    ):

        auth_service.refresh(
            nuevos_tokens["refresh_token"]
        )


# ==========================================
# 5. ROLLBACK DURANTE LOGOUT
# ==========================================

def test_logout_rolls_back_session_revocation(
    sesion_temporal,
    monkeypatch,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    original = session_repository.revoke_session

    with monkeypatch.context() as patch:

        patch.setattr(
            session_repository,
            "revoke_session",
            fallar_despues_de_ejecutar(
                original
            ),
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.logout(
                sesion_temporal["tokens"]["refresh_token"]
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )

    verificar_sesion_activa(
        usuario_id,
        sesion_temporal["session_id"],
    )


# ==========================================
# 6. ROLLBACK DURANTE CAMBIO DE PASSWORD
# ==========================================

@pytest.mark.parametrize(
    "momento",
    [
        "hash_password",
        "update_password",
        "revoke_user_sessions",
    ],
)
def test_change_password_rolls_back(
    sesion_temporal,
    monkeypatch,
    momento,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with monkeypatch.context() as patch:

        if momento == "hash_password":

            patch.setattr(
                auth_service,
                "hash_password",
                provocar_fallo,
            )

        elif momento == "update_password":

            patch.setattr(
                user_repository,
                "update_password",
                fallar_despues_de_ejecutar(
                    user_repository.update_password
                ),
            )

        else:

            patch.setattr(
                session_repository,
                "revoke_user_sessions",
                fallar_despues_de_ejecutar(
                    session_repository.revoke_user_sessions
                ),
            )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.change_password(
                usuario_id=usuario_id,
                session_id=sesion_temporal["session_id"],
                current_password=PASSWORD,
                new_password=NEW_PASSWORD,
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


def test_password_change_rolls_back_if_no_sessions_revoked(
    sesion_temporal,
    monkeypatch,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with monkeypatch.context() as patch:

        patch.setattr(
            session_repository,
            "revoke_user_sessions",
            lambda *args, **kwargs: 0,
        )

        with pytest.raises(
            InternalServerError
        ):

            auth_service.change_password(
                usuario_id=usuario_id,
                session_id=sesion_temporal["session_id"],
                current_password=PASSWORD,
                new_password=NEW_PASSWORD,
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


def test_password_rollback_preserves_multiple_sessions(
    sesion_temporal,
    monkeypatch,
):

    usuario = sesion_temporal["usuario"]

    segundos_tokens = auth_service.login(
        usuario=usuario["username"],
        password=PASSWORD,
    )

    estado_anterior = obtener_estado_usuario(
        usuario["id"]
    )

    assert len(
        estado_anterior["sesiones"]
    ) == 2

    with monkeypatch.context() as patch:

        patch.setattr(
            session_repository,
            "revoke_user_sessions",
            fallar_despues_de_ejecutar(
                session_repository.revoke_user_sessions
            ),
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.change_password(
                usuario_id=usuario["id"],
                session_id=sesion_temporal["session_id"],
                current_password=PASSWORD,
                new_password=NEW_PASSWORD,
            )

    verificar_estado_sin_cambios(
        usuario["id"],
        estado_anterior,
    )

    verificar_sesion_activa(
        usuario["id"],
        sesion_temporal["session_id"],
    )

    verificar_sesion_activa(
        usuario["id"],
        obtener_session_id(
            segundos_tokens
        ),
    )


def test_password_change_can_succeed_after_rollback(
    sesion_temporal,
    monkeypatch,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    parametros = {
        "usuario_id": usuario_id,
        "session_id": sesion_temporal["session_id"],
        "current_password": PASSWORD,
        "new_password": NEW_PASSWORD,
    }

    with monkeypatch.context() as patch:

        patch.setattr(
            session_repository,
            "revoke_user_sessions",
            provocar_fallo,
        )

        with pytest.raises(
            SimulatedTransactionError
        ):

            auth_service.change_password(
                **parametros
            )

    resultado = auth_service.change_password(
        **parametros
    )

    assert resultado["requires_login"] is True

    tokens = auth_service.login(
        usuario=sesion_temporal["usuario"]["username"],
        password=NEW_PASSWORD,
    )

    verificar_sesion_activa(
        usuario_id,
        obtener_session_id(tokens),
    )


# ==========================================
# 7. ROLLBACK DURANTE CAMBIO DE ROL
# ==========================================

@pytest.mark.parametrize(
    "operacion",
    [
        "put",
        "patch",
    ],
)
@pytest.mark.parametrize(
    "momento",
    [
        "update_usuario",
        "revoke_user_sessions",
    ],
)
def test_role_change_rolls_back(
    sesion_temporal,
    monkeypatch,
    operacion,
    momento,
):

    usuario = sesion_temporal["usuario"]

    estado_anterior = obtener_estado_usuario(
        usuario["id"]
    )

    with monkeypatch.context() as patch:

        if momento == "update_usuario":

            patch.setattr(
                user_repository,
                "update_usuario",
                fallar_despues_de_ejecutar(
                    user_repository.update_usuario
                ),
            )

        else:

            patch.setattr(
                session_repository,
                "revoke_user_sessions",
                fallar_despues_de_ejecutar(
                    session_repository.revoke_user_sessions
                ),
            )

        with pytest.raises(
            InternalServerError
        ):

            if operacion == "put":

                user_service.actualizar_usuario(
                    usuario_id=usuario["id"],
                    username=usuario["username"],
                    nombre=usuario["nombre"],
                    email=usuario["email"],
                    rol="consulta",
                )

            else:

                user_service.editar_usuario_parcial(
                    usuario_id=usuario["id"],
                    rol="consulta",
                )

    verificar_estado_sin_cambios(
        usuario["id"],
        estado_anterior,
    )


# ==========================================
# 8. ROLLBACK DURANTE DESACTIVACIÓN
# ==========================================

@pytest.mark.parametrize(
    "momento",
    [
        "update_estado",
        "revoke_user_sessions",
    ],
)
def test_user_deactivation_rolls_back(
    sesion_temporal,
    monkeypatch,
    momento,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with monkeypatch.context() as patch:

        if momento == "update_estado":

            patch.setattr(
                user_repository,
                "update_estado",
                fallar_despues_de_ejecutar(
                    user_repository.update_estado
                ),
            )

        else:

            patch.setattr(
                session_repository,
                "revoke_user_sessions",
                fallar_despues_de_ejecutar(
                    session_repository.revoke_user_sessions
                ),
            )

        with pytest.raises(
            InternalServerError
        ):

            user_service.cambiar_estado_usuario(
                usuario_id=usuario_id,
                activo=False,
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )


# ==========================================
# 9. ROLLBACK DURANTE ELIMINACIÓN
# ==========================================

def test_user_deletion_rolls_back_cascade(
    sesion_temporal,
    monkeypatch,
):

    usuario_id = (
        sesion_temporal["usuario"]["id"]
    )

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    with monkeypatch.context() as patch:

        patch.setattr(
            user_repository,
            "delete_usuario",
            fallar_despues_de_ejecutar(
                user_repository.delete_usuario
            ),
        )

        with pytest.raises(
            InternalServerError
        ):

            user_service.eliminar_usuario(
                usuario_id=usuario_id
            )

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )

    verificar_sesion_activa(
        usuario_id,
        sesion_temporal["session_id"],
    )


# ==========================================
# 10. LIBERACIÓN DE BLOQUEOS
# ==========================================

def test_user_row_lock_released_after_rollback(
    usuario_temporal,
):

    usuario_id = usuario_temporal["id"]

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction() as conn:

            usuario = (
                user_repository.find_by_id_for_update(
                    conn=conn,
                    usuario_id=usuario_id,
                )
            )

            assert usuario is not None

            provocar_fallo()

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT id
                FROM public.usuarios
                WHERE id = %s
                FOR UPDATE NOWAIT
                """,
                (usuario_id,),
            )

            assert cur.fetchone() is not None


def test_session_lock_released_after_rollback(
    sesion_temporal,
):

    session_id = (
        sesion_temporal["session_id"]
    )

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction() as conn:

            sesion = session_repository.lock_session(
                conn=conn,
                session_id=session_id,
            )

            assert sesion is not None

            provocar_fallo()

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT id
                FROM public.sesiones_usuario
                WHERE id = %s
                FOR UPDATE NOWAIT
                """,
                (str(session_id),),
            )

            assert cur.fetchone() is not None


def test_admin_advisory_lock_released_after_rollback():

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction() as conn:

            user_repository.lock_admin_users(
                conn
            )

            provocar_fallo()

    with transaction() as conn:

        with conn.cursor() as cur:

            cur.execute(
                """
                SELECT pg_try_advisory_xact_lock(
                    %s::bigint
                )
                """,
                (
                    user_repository.ADMIN_USERS_LOCK_KEY,
                ),
            )

            assert cur.fetchone()[0] is True


# ==========================================
# 11. ROLLBACK DE SESIÓN Y REFRESH TOKEN
# ==========================================

def test_session_and_refresh_token_are_atomic(
    usuario_temporal,
):

    usuario_id = usuario_temporal["id"]

    estado_anterior = obtener_estado_usuario(
        usuario_id
    )

    session_id = uuid4()

    token_id = uuid4()

    token_hash = hash_refresh_token(
        uuid4().hex
    )

    with pytest.raises(
        SimulatedTransactionError
    ):

        with transaction() as conn:

            session_repository.create_session(
                conn=conn,
                session_id=session_id,
                usuario_id=usuario_id,
                expires_at=(
                    datetime.now(timezone.utc)
                    + timedelta(hours=1)
                ),
            )

            session_repository.create_refresh_token(
                conn=conn,
                token_id=token_id,
                session_id=session_id,
                token_hash=token_hash,
            )

            provocar_fallo()

    verificar_estado_sin_cambios(
        usuario_id,
        estado_anterior,
    )

    with transaction() as conn:

        sesion = (
            session_repository.find_session_by_id(
                conn=conn,
                session_id=session_id,
            )
        )

        refresh_token = (
            session_repository.find_refresh_token_by_hash(
                conn=conn,
                token_hash=token_hash,
            )
        )

    assert sesion is None

    assert refresh_token is None

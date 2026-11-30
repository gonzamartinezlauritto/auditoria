from unittest.mock import Mock

import pytest

from app.exceptions.security_exceptions import (
    UltimoAdministradorActivoError,
)
from app.services import user_service


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture
def conn():
    return Mock()


@pytest.fixture
def admin_activo():
    return {
        "id": 100,
        "username": "admin_test",
        "rol": "admin",
        "activo": True,
    }


@pytest.fixture
def admin_inactivo():
    return {
        "id": 101,
        "username": "admin_inactivo_test",
        "rol": "admin",
        "activo": False,
    }


@pytest.fixture
def operador_activo():
    return {
        "id": 102,
        "username": "operador_test",
        "rol": "operador",
        "activo": True,
    }


@pytest.fixture
def configurar_total_admins(monkeypatch):

    def configurar(total: int):

        contador = Mock(return_value=total)

        monkeypatch.setattr(
            user_service.user_repository,
            "count_active_admins",
            contador,
        )

        return contador

    return configurar


# ==========================================
# PRUEBA 1
# IMPEDIR CAMBIO DE ROL DEL ÚLTIMO ADMIN
# ==========================================

def test_last_admin_cannot_change_role(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    with pytest.raises(UltimoAdministradorActivoError):

        user_service._validar_proteccion_ultimo_admin(
            conn=conn,
            usuario_actual=admin_activo,
            rol_nuevo="operador",
        )

    contador.assert_called_once_with(conn=conn)


# ==========================================
# PRUEBA 2
# IMPEDIR DESACTIVACIÓN DEL ÚLTIMO ADMIN
# ==========================================

def test_last_admin_cannot_be_disabled(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    with pytest.raises(UltimoAdministradorActivoError):

        user_service._validar_proteccion_ultimo_admin(
            conn=conn,
            usuario_actual=admin_activo,
            activo_nuevo=False,
        )

    contador.assert_called_once_with(conn=conn)


# ==========================================
# PRUEBA 3
# IMPEDIR ELIMINACIÓN DEL ÚLTIMO ADMIN
# ==========================================

def test_last_admin_cannot_be_deleted(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    with pytest.raises(UltimoAdministradorActivoError):

        user_service._validar_proteccion_ultimo_admin(
            conn=conn,
            usuario_actual=admin_activo,
            eliminar=True,
        )

    contador.assert_called_once_with(conn=conn)


# ==========================================
# PRUEBA 4
# PERMITIR CONSERVAR EL ROL ADMIN
# ==========================================

def test_last_admin_can_keep_role(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=admin_activo,
        rol_nuevo="admin",
    )

    contador.assert_not_called()


# ==========================================
# PRUEBA 5
# PERMITIR CONSERVAR EL ESTADO ACTIVO
# ==========================================

def test_last_admin_can_remain_active(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=admin_activo,
        activo_nuevo=True,
    )

    contador.assert_not_called()


# ==========================================
# PRUEBA 6
# PERMITIR EDICIÓN SIN CAMBIOS DE SEGURIDAD
# ==========================================

def test_last_admin_can_edit_profile(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=admin_activo,
    )

    contador.assert_not_called()


# ==========================================
# PRUEBA 7
# PERMITIR CAMBIO DE ROL CON DOS ADMINS
# ==========================================

def test_admin_can_change_role_when_two_exist(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(2)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=admin_activo,
        rol_nuevo="operador",
    )

    contador.assert_called_once_with(conn=conn)


# ==========================================
# PRUEBA 8
# PERMITIR DESACTIVACIÓN CON DOS ADMINS
# ==========================================

def test_admin_can_be_disabled_when_two_exist(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(2)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=admin_activo,
        activo_nuevo=False,
    )

    contador.assert_called_once_with(conn=conn)


# ==========================================
# PRUEBA 9
# PERMITIR ELIMINACIÓN CON DOS ADMINS
# ==========================================

def test_admin_can_be_deleted_when_two_exist(
    conn,
    admin_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(2)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=admin_activo,
        eliminar=True,
    )

    contador.assert_called_once_with(conn=conn)


# ==========================================
# PRUEBA 10
# PERMITIR DESACTIVACIÓN DE OPERADOR
# ==========================================

def test_operator_can_be_disabled(
    conn,
    operador_activo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=operador_activo,
        activo_nuevo=False,
    )

    contador.assert_not_called()


# ==========================================
# PRUEBA 11
# PERMITIR ELIMINACIÓN DE ADMIN INACTIVO
# ==========================================

def test_inactive_admin_can_be_deleted(
    conn,
    admin_inactivo,
    configurar_total_admins,
):

    contador = configurar_total_admins(1)

    user_service._validar_proteccion_ultimo_admin(
        conn=conn,
        usuario_actual=admin_inactivo,
        eliminar=True,
    )

    contador.assert_not_called()


# ==========================================
# PRUEBA 12
# VALIDAR CONTRATO DE LA EXCEPCIÓN
# ==========================================

def test_last_admin_exception_contract():

    error = UltimoAdministradorActivoError()

    assert error.status_code == 409

    assert error.code == "last_active_admin"

    assert error.message == (
        "No se puede eliminar, desactivar o cambiar "
        "el rol del último administrador activo."
    )
import httpx
import pytest

from tests.conftest import (
    BASE_URL,
    TIMEOUT,
    login_user,
)


# =========================================================
# CONFIGURACIÓN
# =========================================================

ENDPOINT = "/cupones"

FECHA = 20261021
TURNO = "PV"
AGENCIA = 97

TOTAL_CUPONES = 69
TOTAL_REGISTROS = 1835
TOTAL_APOSTADO = 218510.0

TOTAL_GANADORES = 9
TOTAL_PREMIOS = 11
TOTAL_PREMIADO = 231550.0

FILTROS_BASE = {
    "fecha_desde": FECHA,
    "turno": TURNO,
    "agencia": AGENCIA,
}

CAMPOS_IDENTIDAD = (
    "fecha_sorteo",
    "turno",
    "agencia",
    "subagencia",
    "maquina",
    "numero_cupon",
    "estado",
)

CAMPOS_CUPON = {
    "fecha_sorteo",
    "turno",
    "agencia",
    "subagencia",
    "maquina",
    "maquina_real",
    "numero_cupon",
    "fecha_emision",
    "hora_emision",
    "numeros_apuesta",
    "codigos_extractos",
    "cantidad_extractos",
    "cantidad_lineas",
    "cantidad_registros",
    "importe_apostado",
    "estado",
    "anulado",
    "tiene_premio",
    "cantidad_premios",
    "importe_premiado",
    "n_apues",
    "codigo_extracto",
}


# =========================================================
# FIXTURES
# =========================================================

@pytest.fixture(scope="module")
def cupones_admin_client(credentials):

    with httpx.Client(
        base_url=BASE_URL,
        timeout=TIMEOUT,
    ) as client:

        data = login_user(
            client,
            credentials["admin"],
        )

        assert data["usuario"]["rol"] == "admin"

        client.headers["Authorization"] = (
            f"Bearer {data['access_token']}"
        )

        try:
            yield client

        finally:
            client.post("/auth/logout")


@pytest.fixture(scope="module")
def listado_completo(cupones_admin_client):

    return consultar_cupones(
        cupones_admin_client,
        sin_paginacion=True,
    )


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def consultar_cupones(client, **filtros):

    params = {
        **FILTROS_BASE,
        **filtros,
    }

    # Eliminar parámetros opcionales no informados.
    params = {
        clave: valor
        for clave, valor in params.items()
        if valor is not None
    }

    response = client.get(
        ENDPOINT,
        params=params,
    )

    assert response.status_code == 200, (
        f"HTTP {response.status_code}: "
        f"{response.text}"
    )

    data = response.json()

    assert isinstance(data["cupones"], list)

    assert data["cantidad_cupones"] == len(
        data["cupones"]
    )

    return data


def identidad_cupon(cupon):

    return tuple(
        cupon[campo]
        for campo in CAMPOS_IDENTIDAD
    )


def verificar_sin_duplicados(cupones):

    identidades = [
        identidad_cupon(cupon)
        for cupon in cupones
    ]

    assert len(identidades) == len(
        set(identidades)
    ), "Se encontraron cupones duplicados"


def verificar_error_validacion(response):

    assert response.status_code == 422

    data = response.json()

    assert isinstance(data, dict)

    # ======================================
    # VALIDACIÓN AUTOMÁTICA DE FASTAPI
    # ======================================

    if "detail" in data:

        assert set(data) == {"detail"}

        detalles = data["detail"]

        assert isinstance(detalles, list)
        assert len(detalles) > 0

        for detalle in detalles:

            assert isinstance(detalle, dict)

            assert set(detalle) == {
                "type",
                "loc",
                "msg",
            }

            assert isinstance(detalle["type"], str)
            assert isinstance(detalle["loc"], list)
            assert isinstance(detalle["msg"], str)

            assert detalle["type"]
            assert detalle["loc"]
            assert detalle["msg"]

    # ======================================
    # VALIDACIÓN MANUAL DE NEGOCIO
    # ======================================

    else:

        assert set(data) == {"ok", "error"}

        assert data["ok"] is False

        error = data["error"]

        assert isinstance(error, dict)

        assert set(error) == {
            "code",
            "message",
        }

        assert error["code"] == "validation_error"

        assert error["message"] == (
            "La solicitud contiene datos inválidos."
        )

# =========================================================
# PAGINACIÓN
# =========================================================

def test_paginacion_predeterminada(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
    )

    assert data["pagina"] == 1
    assert data["limite"] == 20
    assert data["sin_paginacion"] is False
    assert data["cantidad_cupones"] == 20
    assert data["hay_mas"] is True

    verificar_sin_duplicados(data["cupones"])


@pytest.mark.parametrize(
    "limite",
    [1, 5, 10, 20, 50, 100],
)
def test_limite_personalizado(
    cupones_admin_client,
    limite,
):

    data = consultar_cupones(
        cupones_admin_client,
        limite=limite,
    )

    assert data["limite"] == limite

    assert data["cantidad_cupones"] == min(
        limite,
        TOTAL_CUPONES,
    )

    assert data["hay_mas"] == (
        TOTAL_CUPONES > limite
    )


@pytest.mark.parametrize(
    "pagina,cantidad,hay_mas",
    [
        (1, 20, True),
        (2, 20, True),
        (3, 20, True),
        (4, 9, False),
        (5, 0, False),
    ],
)
def test_distribucion_paginas(
    cupones_admin_client,
    pagina,
    cantidad,
    hay_mas,
):

    data = consultar_cupones(
        cupones_admin_client,
        pagina=pagina,
        limite=20,
    )

    assert data["pagina"] == pagina
    assert data["cantidad_cupones"] == cantidad
    assert data["hay_mas"] is hay_mas

    verificar_sin_duplicados(data["cupones"])


def test_paginacion_sin_perdidas_ni_duplicados(
    cupones_admin_client,
    listado_completo,
):

    cupones_paginados = []

    for pagina in range(1, 5):

        data = consultar_cupones(
            cupones_admin_client,
            pagina=pagina,
            limite=20,
        )

        cupones_paginados.extend(
            data["cupones"]
        )

    assert len(cupones_paginados) == TOTAL_CUPONES

    verificar_sin_duplicados(
        cupones_paginados
    )

    assert (
        cupones_paginados
        == listado_completo["cupones"]
    )


# =========================================================
# CONSULTA SIN PAGINACIÓN
# =========================================================

def test_consulta_sin_paginacion(
    listado_completo,
):

    assert listado_completo["pagina"] == 1
    assert listado_completo["limite"] is None
    assert listado_completo["sin_paginacion"] is True

    assert (
        listado_completo["cantidad_cupones"]
        == TOTAL_CUPONES
    )

    assert listado_completo["hay_mas"] is False

    verificar_sin_duplicados(
        listado_completo["cupones"]
    )


def test_sin_paginacion_por_numero_cupon(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        agencia=None,
        numero_cupon=110,
        sin_paginacion=True,
    )

    assert data["cantidad_cupones"] >= 1
    assert data["hay_mas"] is False

    assert all(
        cupon["numero_cupon"] == 110
        for cupon in data["cupones"]
    )

    verificar_sin_duplicados(
        data["cupones"]
    )


# =========================================================
# ESTRUCTURA DE RESPUESTA
# =========================================================

def test_estructura_cupones(
    listado_completo,
):

    for cupon in listado_completo["cupones"]:

        assert CAMPOS_CUPON.issubset(
            cupon.keys()
        )

        assert cupon["cantidad_extractos"] == len(
            cupon["codigos_extractos"]
        )

        assert cupon["cantidad_lineas"] >= 1

        assert (
            cupon["cantidad_registros"]
            >= cupon["cantidad_lineas"]
        )

        assert cupon["importe_apostado"] >= 0
        assert cupon["importe_premiado"] >= 0

        assert cupon["estado"] == "N"
        assert cupon["anulado"] is False

        assert len(
            cupon["codigos_extractos"]
        ) == len(
            set(cupon["codigos_extractos"])
        )

        assert len(
            cupon["numeros_apuesta"]
        ) == len(
            set(cupon["numeros_apuesta"])
        )


# =========================================================
# AGRUPACIÓN DE EXTRACTOS
# =========================================================

def test_cupon_con_siete_extractos(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        subagencia=2,
        maquina=1,
        numero_cupon=110,
        sin_paginacion=True,
    )

    assert data["cantidad_cupones"] == 1

    cupon = data["cupones"][0]

    assert cupon["numero_cupon"] == 110
    assert cupon["maquina_real"] == 24091

    assert cupon["n_apues"] == 2153767561

    assert cupon["numeros_apuesta"] == [
        2153767561
    ]

    assert cupon["codigos_extractos"] == [
        50, 51, 52, 53, 54, 55, 56
    ]

    assert cupon["cantidad_extractos"] == 7
    assert cupon["cantidad_lineas"] == 3
    assert cupon["cantidad_registros"] == 21

    assert cupon["importe_apostado"] == 2100.0
    assert cupon["codigo_extracto"] is None

    assert cupon["tiene_premio"] is False


def test_cupon_con_un_extracto(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        subagencia=3,
        maquina=1,
        numero_cupon=3850,
    )

    assert data["cantidad_cupones"] == 1

    cupon = data["cupones"][0]

    assert cupon["cantidad_extractos"] == 1
    assert cupon["codigos_extractos"] == [51]
    assert cupon["codigo_extracto"] == 51

    assert cupon["cantidad_lineas"] == 6
    assert cupon["cantidad_registros"] == 6

    assert cupon["importe_apostado"] == 3000.0
    assert cupon["importe_premiado"] == 1750.0


# =========================================================
# VALIDACIÓN ECONÓMICA
# =========================================================

def test_total_registros(
    listado_completo,
):

    total = sum(
        cupon["cantidad_registros"]
        for cupon in listado_completo["cupones"]
    )

    assert total == TOTAL_REGISTROS


def test_total_importe_apostado(
    listado_completo,
):

    total = sum(
        cupon["importe_apostado"]
        for cupon in listado_completo["cupones"]
    )

    assert total == pytest.approx(
        TOTAL_APOSTADO,
        rel=0,
        abs=0.001,
    )


def test_total_importe_premiado(
    listado_completo,
):

    total = sum(
        cupon["importe_premiado"]
        for cupon in listado_completo["cupones"]
    )

    assert total == pytest.approx(
        TOTAL_PREMIADO,
        rel=0,
        abs=0.001,
    )


def test_total_cantidad_premios(
    listado_completo,
):

    total = sum(
        cupon["cantidad_premios"]
        for cupon in listado_completo["cupones"]
    )

    assert total == TOTAL_PREMIOS


# =========================================================
# CUPONES GANADORES
# =========================================================

def test_solo_cupones_ganadores(
    cupones_admin_client,
    listado_completo,
):

    data = consultar_cupones(
        cupones_admin_client,
        solo_ganadores=True,
        sin_paginacion=True,
    )

    assert (
        data["cantidad_cupones"]
        == TOTAL_GANADORES
    )

    esperados = [
        cupon
        for cupon in listado_completo["cupones"]
        if cupon["tiene_premio"]
    ]

    assert data["cupones"] == esperados

    for cupon in data["cupones"]:

        assert cupon["estado"] == "N"
        assert cupon["anulado"] is False
        assert cupon["tiene_premio"] is True
        assert cupon["cantidad_premios"] > 0
        assert cupon["importe_premiado"] > 0


@pytest.mark.parametrize(
    "subagencia,numero,premios,importe",
    [
        (1, 3640, 1, 100.0),
        (1, 3642, 1, 700.0),
        (3, 3844, 1, 1400.0),
        (3, 3850, 1, 1750.0),
        (4, 2527, 1, 7000.0),
        (107, 4981, 2, 215000.0),
        (108, 5641, 1, 700.0),
        (108, 5642, 2, 4200.0),
        (108, 5644, 1, 700.0),
    ],
)
def test_importe_individual_cupon_ganador(
    listado_completo,
    subagencia,
    numero,
    premios,
    importe,
):

    encontrados = [
        cupon
        for cupon in listado_completo["cupones"]
        if cupon["numero_cupon"] == numero
        and cupon["subagencia"] == subagencia
        and cupon["maquina"] == 1
    ]

    assert len(encontrados) == 1

    cupon = encontrados[0]

    assert cupon["tiene_premio"] is True
    assert cupon["cantidad_premios"] == premios

    assert cupon["importe_premiado"] == pytest.approx(
        importe,
        rel=0,
        abs=0.001,
    )


# =========================================================
# CUPONES ANULADOS
# =========================================================

def test_cupones_anulados(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        agencia=None,
        turno=None,
        anulados=True,
    )

    assert data["cantidad_cupones"] > 0

    for cupon in data["cupones"]:

        assert cupon["estado"] == "A"
        assert cupon["anulado"] is True
        assert cupon["tiene_premio"] is False
        assert cupon["cantidad_premios"] == 0
        assert cupon["importe_premiado"] == 0.0

    verificar_sin_duplicados(data["cupones"])


def test_anulados_sin_paginacion(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        turno="M",
        agencia=298,
        anulados=True,
        sin_paginacion=True,
    )

    assert data["cantidad_cupones"] == 3
    assert data["limite"] is None
    assert data["hay_mas"] is False

    numeros = {
        cupon["numero_cupon"]
        for cupon in data["cupones"]
    }

    assert numeros == {
        4859, 2874, 2876
    }

    for cupon in data["cupones"]:

        assert cupon["agencia"] == 298
        assert cupon["turno"] == "M"
        assert cupon["estado"] == "A"
        assert cupon["anulado"] is True
        assert cupon["tiene_premio"] is False
        assert cupon["cantidad_premios"] == 0
        assert cupon["importe_premiado"] == 0.0

    total = sum(
        cupon["importe_apostado"]
        for cupon in data["cupones"]
    )

    assert total == pytest.approx(
        20300.0,
        rel=0,
        abs=0.001,
    )


def test_consulta_sin_coincidencias(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        anulados=True,
    )

    assert data["cantidad_cupones"] == 0
    assert data["cupones"] == []
    assert data["hay_mas"] is False


# =========================================================
# FILTROS
# =========================================================

def test_filtro_agencia(
    listado_completo,
):

    assert listado_completo["cupones"]

    assert all(
        cupon["agencia"] == AGENCIA
        for cupon in listado_completo["cupones"]
    )


def test_filtro_fecha_y_turno(
    listado_completo,
):

    assert listado_completo["cupones"]

    for cupon in listado_completo["cupones"]:

        assert cupon["fecha_sorteo"] == FECHA
        assert cupon["turno"] == TURNO


def test_filtro_subagencia_y_maquina(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        subagencia=2,
        maquina=1,
        sin_paginacion=True,
    )

    assert data["cantidad_cupones"] == 6

    for cupon in data["cupones"]:

        assert cupon["subagencia"] == 2
        assert cupon["maquina"] == 1


def test_filtro_codigo_extracto(
    cupones_admin_client,
    listado_completo,
):

    data = consultar_cupones(
        cupones_admin_client,
        codigo_extracto=50,
        sin_paginacion=True,
    )

    assert data["cantidad_cupones"] == 47

    esperados = {
        identidad_cupon(cupon)
        for cupon in listado_completo["cupones"]
        if 50 in cupon["codigos_extractos"]
    }

    obtenidos = {
        identidad_cupon(cupon)
        for cupon in data["cupones"]
    }

    assert obtenidos == esperados

    for cupon in data["cupones"]:

        assert cupon["codigo_extracto"] == 50
        assert cupon["codigos_extractos"] == [50]
        assert cupon["cantidad_extractos"] == 1

    verificar_sin_duplicados(data["cupones"])


def test_importes_filtrados_por_extracto(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        subagencia=1,
        maquina=1,
        numero_cupon=3640,
        codigo_extracto=50,
    )

    assert data["cantidad_cupones"] == 1

    cupon = data["cupones"][0]

    assert cupon["cantidad_extractos"] == 1
    assert cupon["cantidad_lineas"] == 14
    assert cupon["cantidad_registros"] == 14

    assert cupon["importe_apostado"] == 140.0
    assert cupon["importe_premiado"] == 0.0

    assert cupon["tiene_premio"] is False


# =========================================================
# VALIDACIONES
# =========================================================

@pytest.mark.parametrize(
    "filtros",
    [
        {"fecha_desde": None},
        {"fecha_desde": 20261301},
        {"fecha_desde": 20260230},
        {"fecha_desde": 202610},
        {"fecha_hasta": 20261020},
        {"fecha_hasta": 20261028},
        {"fecha": 20261022},
        {"turno": "INVALIDO"},
        {"pagina": 0},
        {"pagina": -1},
        {"limite": 0},
        {"limite": 101},
        {"agencia": -1},
        {"subagencia": -1},
        {"maquina": -1},
        {"numero_cupon": -1},
        {"codigo_extracto": -1},
        {"anulados": "INVALIDO"},
        {"solo_ganadores": "INVALIDO"},
        {"sin_paginacion": "INVALIDO"},
        {
            "anulados": True,
            "solo_ganadores": True,
        },
        {
            "sin_paginacion": True,
            "pagina": 2,
        },
    ],
)
def test_rechazar_parametros_invalidos(
    cupones_admin_client,
    filtros,
):

    params = {
        **FILTROS_BASE,
        **filtros,
    }

    params = {
        clave: valor
        for clave, valor in params.items()
        if valor is not None
    }

    response = cupones_admin_client.get(
        ENDPOINT,
        params=params,
    )

    verificar_error_validacion(response)


# =========================================================
# COMPATIBILIDAD
# =========================================================

def test_compatibilidad_parametro_fecha(
    cupones_admin_client,
):

    response = cupones_admin_client.get(
        ENDPOINT,
        params={
            "fecha": FECHA,
            "turno": TURNO,
            "agencia": AGENCIA,
            "sin_paginacion": True,
        },
    )

    assert response.status_code == 200

    assert (
        response.json()["cantidad_cupones"]
        == TOTAL_CUPONES
    )


# =========================================================
# SEGURIDAD
# =========================================================

def test_consulta_sin_token(client):

    response = client.get(
        ENDPOINT,
        params=FILTROS_BASE,
    )

    assert response.status_code == 401


def test_consulta_token_invalido(client):

    response = client.get(
        ENDPOINT,
        params=FILTROS_BASE,
        headers={
            "Authorization": "Bearer token_invalido",
        },
    )

    assert response.status_code == 401


def test_acceso_administrador(
    cupones_admin_client,
):

    data = consultar_cupones(
        cupones_admin_client,
        limite=1,
    )

    assert data["cantidad_cupones"] == 1


def test_acceso_operador(
    operator_client,
):

    data = consultar_cupones(
        operator_client,
        limite=1,
    )

    assert data["cantidad_cupones"] == 1
    
# =========================================================
# ORDENAMIENTO POR FECHA Y HORA DE EMISIÓN
# =========================================================

def clave_orden_emision(cupon):

    fecha = cupon["fecha_emision"]
    hora = cupon["hora_emision"]

    return (
        fecha is not None,
        fecha or 0,
        hora is not None,
        hora or "",
    )


def verificar_orden_emision(cupones):

    claves = [
        clave_orden_emision(cupon)
        for cupon in cupones
    ]

    assert claves == sorted(
        claves,
        reverse=True,
    ), "Los cupones no están ordenados por fecha y hora de emisión"


def test_orden_emision_sin_paginacion(
    listado_completo,
):

    cupones = listado_completo["cupones"]

    assert len(cupones) > 1

    verificar_orden_emision(cupones)


@pytest.mark.parametrize(
    "pagina",
    [1, 2, 3, 4],
)
def test_orden_emision_con_paginacion(
    cupones_admin_client,
    pagina,
):

    data = consultar_cupones(
        cupones_admin_client,
        pagina=pagina,
        limite=20,
    )

    assert data["cantidad_cupones"] > 0

    verificar_orden_emision(
        data["cupones"]
    )


def test_orden_emision_entre_paginas(
    cupones_admin_client,
):

    primera = consultar_cupones(
        cupones_admin_client,
        pagina=1,
        limite=20,
    )

    segunda = consultar_cupones(
        cupones_admin_client,
        pagina=2,
        limite=20,
    )

    assert primera["cupones"]
    assert segunda["cupones"]

    cupones = (
        primera["cupones"]
        + segunda["cupones"]
    )

    verificar_orden_emision(cupones)

    verificar_sin_duplicados(cupones)


def test_orden_emision_consistente(
    cupones_admin_client,
):

    primera = consultar_cupones(
        cupones_admin_client,
        pagina=1,
        limite=20,
    )

    segunda = consultar_cupones(
        cupones_admin_client,
        pagina=1,
        limite=20,
    )

    assert primera["cupones"] == segunda["cupones"]


# =========================================================
# CONSULTAS SIN PAGINACIÓN SIN FILTROS OBLIGATORIOS
# =========================================================

def test_sin_paginacion_sin_agencia_ni_cupon(
    cupones_admin_client,
    listado_completo,
):

    data = consultar_cupones(
        cupones_admin_client,
        agencia=None,
        numero_cupon=None,
        subagencia=2,
        sin_paginacion=True,
    )

    assert data["pagina"] == 1
    assert data["limite"] is None
    assert data["sin_paginacion"] is True
    assert data["hay_mas"] is False

    assert data["cantidad_cupones"] > 0

    for cupon in data["cupones"]:

        assert cupon["subagencia"] == 2
        assert cupon["fecha_sorteo"] == FECHA
        assert cupon["turno"] == TURNO

    esperados = {
        identidad_cupon(cupon)
        for cupon in listado_completo["cupones"]
        if cupon["subagencia"] == 2
    }

    obtenidos = {
        identidad_cupon(cupon)
        for cupon in data["cupones"]
    }

    assert esperados
    assert esperados.issubset(obtenidos)

    verificar_sin_duplicados(
        data["cupones"]
    )

    verificar_orden_emision(
        data["cupones"]
    )


def test_sin_paginacion_solo_fecha(
    cupones_admin_client,
):

    # Fecha sin registros esperados.
    # Permite verificar que ningún filtro
    # adicional sea obligatorio.

    response = cupones_admin_client.get(
        ENDPOINT,
        params={
            "fecha_desde": 20000101,
            "sin_paginacion": True,
        },
    )

    assert response.status_code == 200, (
        response.text
    )

    data = response.json()

    assert data["pagina"] == 1
    assert data["limite"] is None
    assert data["sin_paginacion"] is True
    assert data["hay_mas"] is False
    assert data["cantidad_cupones"] == 0
    assert data["cupones"] == []


def test_sin_paginacion_fecha_obligatoria(
    cupones_admin_client,
):

    response = cupones_admin_client.get(
        ENDPOINT,
        params={
            "sin_paginacion": True,
        },
    )

    verificar_error_validacion(response)

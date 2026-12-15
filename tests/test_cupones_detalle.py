from collections import Counter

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

ENDPOINT = "/cupones/detalle"
ENDPOINT_LISTADO = "/cupones"

FECHA = 20261021

CUPON_NORMAL = {
    "fecha_sorteo": FECHA,
    "turno": "PV",
    "agencia": 97,
    "subagencia": 2,
    "maquina": 1,
    "numero_cupon": 110,
    "estado": "N",
}

CUPON_GANADOR = {
    "fecha_sorteo": FECHA,
    "turno": "PV",
    "agencia": 97,
    "subagencia": 1,
    "maquina": 1,
    "numero_cupon": 3640,
    "estado": "N",
}

CUPON_REDOBLONA = {
    "fecha_sorteo": FECHA,
    "turno": "M",
    "agencia": 251,
    "subagencia": 4,
    "maquina": 2,
    "numero_cupon": 6568,
    "estado": "N",
}

CUPON_ANULADO = {
    "fecha_sorteo": FECHA,
    "turno": "M",
    "agencia": 298,
    "subagencia": 15,
    "maquina": 1,
    "numero_cupon": 4859,
    "estado": "A",
}

CASOS_CUPONES = [
    pytest.param(CUPON_NORMAL, id="normal"),
    pytest.param(CUPON_GANADOR, id="ganador"),
    pytest.param(CUPON_REDOBLONA, id="redoblona"),
    pytest.param(CUPON_ANULADO, id="anulado"),
]

CAMPOS_IDENTIDAD = (
    "fecha_sorteo",
    "turno",
    "agencia",
    "subagencia",
    "maquina",
    "numero_cupon",
    "estado",
)

CAMPOS_DETALLE = {
    *CAMPOS_IDENTIDAD,
    "maquina_real",
    "n_apues",
    "numeros_apuesta",
    "fecha_emision",
    "hora_emision",
    "anulado",
    "codigos_extractos",
    "cantidad_extractos",
    "cantidad_lineas",
    "cantidad_registros",
    "cantidad_jugadas",
    "importe_apostado",
    "tiene_premio",
    "cantidad_premios",
    "importe_premiado",
    "extractos",
    "jugadas",
}

CAMPOS_EXTRACTO = {
    "codigo_extracto",
    "codigo_loteria",
    "nombre_extracto",
    "provincia",
    "cantidad_registros",
    "cantidad_premios",
    "importe_apostado",
    "importe_premiado",
    "tiene_premio",
}

CAMPOS_JUGADA = {
    "tipo_jugada",
    "linea",
    "linea_detalle",
    "numero_apostado",
    "importe_apostado",
    "importe_premiado",
    "cantidad_premios",
    "cantidad_extractos",
    "tiene_premio",
    "extractos",
}

CAMPOS_JUGADA_EXTRACTO = {
    "codigo_extracto",
    "codigo_loteria",
    "nombre_extracto",
    "provincia",
    "base",
    "detalle",
    "importe_apostado",
    "importe_premiado",
    "tiene_premio",
    "cantidad_premios",
    "premios",
}

CAMPOS_LINEA = {
    "registro_id",
    "linea",
    "numero",
    "cantidad_cifras",
    "alcance_desde",
    "alcance_hasta",
}

CAMPOS_PREMIO = {
    "premio_id",
    "quiniela_exp_id",
    "quiniela_exp_id_redoblona",
    "tipo_jugada",
    "numero_apostado",
    "numero_resultado",
    "orden_resultado",
    "cifras_acertadas",
    "multiplicador",
    "importe_apostado",
    "premio_base_redoblona",
    "importe_premiado",
}


# =========================================================
# FIXTURES
# =========================================================

@pytest.fixture(scope="module")
def detalle_admin_client(credentials):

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


@pytest.fixture(
    scope="module",
    params=CASOS_CUPONES,
)
def detalle_cupon(
    detalle_admin_client,
    request,
):

    return consultar_detalle(
        detalle_admin_client,
        request.param,
    )


@pytest.fixture(scope="module")
def detalle_normal(detalle_admin_client):

    return consultar_detalle(
        detalle_admin_client,
        CUPON_NORMAL,
    )


@pytest.fixture(scope="module")
def detalle_ganador(detalle_admin_client):

    return consultar_detalle(
        detalle_admin_client,
        CUPON_GANADOR,
    )


@pytest.fixture(scope="module")
def detalle_redoblona(detalle_admin_client):

    return consultar_detalle(
        detalle_admin_client,
        CUPON_REDOBLONA,
    )


@pytest.fixture(scope="module")
def detalle_anulado(detalle_admin_client):

    return consultar_detalle(
        detalle_admin_client,
        CUPON_ANULADO,
    )


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def consultar_detalle(client, params):

    response = client.get(
        ENDPOINT,
        params=params,
    )

    assert response.status_code == 200, (
        f"HTTP {response.status_code}: "
        f"{response.text}"
    )

    data = response.json()

    assert isinstance(data, dict)

    for campo in CAMPOS_IDENTIDAD:

        assert data[campo] == params[campo]

    return data


def verificar_importe(obtenido, esperado):

    assert obtenido == pytest.approx(
        esperado,
        rel=0,
        abs=0.001,
    )


def verificar_totales(
    data,
    extractos,
    lineas,
    registros,
    jugadas,
    apostado,
    premios,
    premiado,
):

    assert data["cantidad_extractos"] == extractos
    assert data["cantidad_lineas"] == lineas
    assert data["cantidad_registros"] == registros
    assert data["cantidad_jugadas"] == jugadas
    assert data["cantidad_premios"] == premios

    verificar_importe(
        data["importe_apostado"],
        apostado,
    )

    verificar_importe(
        data["importe_premiado"],
        premiado,
    )

    assert data["tiene_premio"] is (premios > 0)


def obtener_premios(data):

    return [
        premio
        for jugada in data["jugadas"]
        for extracto in jugada["extractos"]
        for premio in extracto["premios"]
    ]


def obtener_registros(data):

    registros = []

    for jugada in data["jugadas"]:

        for extracto in jugada["extractos"]:

            registros.append(
                extracto["base"]
            )

            if extracto["detalle"] is not None:

                registros.append(
                    extracto["detalle"]
                )

    return registros


def verificar_error_http(
    response,
    status,
    code,
    message,
):

    assert response.status_code == status

    assert response.json() == {
        "ok": False,
        "error": {
            "code": code,
            "message": message,
        },
    }


def verificar_error_parametro(
    response,
    campo,
    tipo,
):

    assert response.status_code == 422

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

        assert isinstance(error["msg"], str)
        assert error["msg"]

    assert any(
        error["type"] == tipo
        and error["loc"] == ["query", campo]
        for error in data["detail"]
    )


# =========================================================
# ESTRUCTURA GENERAL
# =========================================================

def test_estructura_detalle(detalle_cupon):

    assert CAMPOS_DETALLE.issubset(
        detalle_cupon.keys()
    )

    assert isinstance(
        detalle_cupon["extractos"],
        list,
    )

    assert isinstance(
        detalle_cupon["jugadas"],
        list,
    )

    assert isinstance(
        detalle_cupon["numeros_apuesta"],
        list,
    )

    assert isinstance(
        detalle_cupon["codigos_extractos"],
        list,
    )

    assert type(detalle_cupon["anulado"]) is bool
    assert type(detalle_cupon["tiene_premio"]) is bool

    assert detalle_cupon["cantidad_lineas"] > 0
    assert detalle_cupon["cantidad_registros"] > 0
    assert detalle_cupon["cantidad_jugadas"] > 0
    assert detalle_cupon["cantidad_extractos"] > 0

    assert detalle_cupon["importe_apostado"] >= 0
    assert detalle_cupon["importe_premiado"] >= 0

    assert detalle_cupon["anulado"] is (
        detalle_cupon["estado"] == "A"
    )

    assert detalle_cupon["tiene_premio"] is (
        detalle_cupon["cantidad_premios"] > 0
    )


def test_estructura_extractos(detalle_cupon):

    for extracto in detalle_cupon["extractos"]:

        assert CAMPOS_EXTRACTO.issubset(
            extracto.keys()
        )

        assert isinstance(
            extracto["codigo_extracto"],
            int,
        )

        assert extracto["cantidad_registros"] > 0
        assert extracto["cantidad_premios"] >= 0
        assert extracto["importe_apostado"] >= 0
        assert extracto["importe_premiado"] >= 0

        assert extracto["tiene_premio"] is (
            extracto["cantidad_premios"] > 0
        )


def test_estructura_jugadas(detalle_cupon):

    for jugada in detalle_cupon["jugadas"]:

        assert CAMPOS_JUGADA.issubset(
            jugada.keys()
        )

        assert jugada["tipo_jugada"] in {
            "normal",
            "redoblona",
        }

        assert isinstance(
            jugada["numero_apostado"],
            str,
        )

        assert jugada["extractos"]

        assert jugada["tiene_premio"] is (
            jugada["cantidad_premios"] > 0
        )

        codigos = {
            extracto["codigo_extracto"]
            for extracto in jugada["extractos"]
        }

        assert jugada["cantidad_extractos"] == len(
            codigos
        )

        for extracto in jugada["extractos"]:

            assert CAMPOS_JUGADA_EXTRACTO.issubset(
                extracto.keys()
            )

            assert CAMPOS_LINEA.issubset(
                extracto["base"].keys()
            )

            assert isinstance(
                extracto["premios"],
                list,
            )

            assert extracto["cantidad_premios"] == len(
                extracto["premios"]
            )

            assert extracto["tiene_premio"] is (
                extracto["cantidad_premios"] > 0
            )

            assert extracto["base"]["linea"] == (
                jugada["linea"]
            )

            if jugada["tipo_jugada"] == "normal":

                assert jugada["linea_detalle"] is None
                assert extracto["detalle"] is None

                assert jugada["numero_apostado"] == (
                    extracto["base"]["numero"]
                )

            else:

                assert jugada["linea_detalle"] is not None
                assert extracto["detalle"] is not None

                assert CAMPOS_LINEA.issubset(
                    extracto["detalle"].keys()
                )

                assert (
                    "alcance_efectivo_desde"
                    in extracto["detalle"]
                )

                assert (
                    "alcance_efectivo_hasta"
                    in extracto["detalle"]
                )

                assert extracto["detalle"]["linea"] == (
                    jugada["linea_detalle"]
                )

                numero_esperado = (
                    f"{extracto['base']['numero']}/"
                    f"{extracto['detalle']['numero']}"
                )

                assert jugada["numero_apostado"] == (
                    numero_esperado
                )


def test_estructura_lineas(detalle_cupon):

    for registro in obtener_registros(detalle_cupon):

        assert CAMPOS_LINEA.issubset(
            registro.keys()
        )

        assert isinstance(
            registro["registro_id"],
            int,
        )

        assert isinstance(
            registro["numero"],
            str,
        )

        assert registro["numero"]

        assert registro["cantidad_cifras"] == len(
            registro["numero"]
        )

        assert 1 <= registro["cantidad_cifras"] <= 4

        assert registro["alcance_desde"] >= 0

        assert (
            registro["alcance_hasta"]
            >= registro["alcance_desde"]
        )


def test_estructura_premios(detalle_cupon):

    for premio in obtener_premios(detalle_cupon):

        assert CAMPOS_PREMIO.issubset(
            premio.keys()
        )

        assert premio["tipo_jugada"] in {
            "normal",
            "aprox_3",
            "aprox_4",
            "redoblona",
        }

        assert isinstance(
            premio["numero_apostado"],
            str,
        )

        assert isinstance(
            premio["numero_resultado"],
            str,
        )

        assert premio["importe_premiado"] > 0

        assert 1 <= premio["orden_resultado"] <= 20

        if premio["tipo_jugada"] == "redoblona":

            assert (
                premio["quiniela_exp_id_redoblona"]
                is not None
            )

            assert (
                premio["premio_base_redoblona"]
                is not None
            )

        else:

            assert (
                premio["quiniela_exp_id_redoblona"]
                is None
            )


# =========================================================
# CUPÓN NORMAL
# =========================================================

def test_cupon_normal(detalle_normal):

    verificar_totales(
        detalle_normal,
        extractos=7,
        lineas=3,
        registros=21,
        jugadas=3,
        apostado=2100.0,
        premios=0,
        premiado=0.0,
    )

    assert detalle_normal["estado"] == "N"
    assert detalle_normal["anulado"] is False

    assert detalle_normal["maquina_real"] == 24091

    assert detalle_normal["n_apues"] == 2153767561

    assert detalle_normal["numeros_apuesta"] == [
        2153767561,
    ]

    assert detalle_normal["codigos_extractos"] == [
        50, 51, 52, 53, 54, 55, 56,
    ]


def test_jugadas_cupon_normal(detalle_normal):

    numeros = [
        jugada["numero_apostado"]
        for jugada in detalle_normal["jugadas"]
    ]

    assert numeros == [
        "4733",
        "733",
        "33",
    ]

    for jugada in detalle_normal["jugadas"]:

        assert jugada["tipo_jugada"] == "normal"
        assert jugada["cantidad_extractos"] == 7

        verificar_importe(
            jugada["importe_apostado"],
            700.0,
        )

        assert jugada["cantidad_premios"] == 0

        for extracto in jugada["extractos"]:

            verificar_importe(
                extracto["importe_apostado"],
                100.0,
            )

            assert extracto["premios"] == []
            assert extracto["detalle"] is None


# =========================================================
# CUPÓN GANADOR
# =========================================================

def test_cupon_ganador(detalle_ganador):

    verificar_totales(
        detalle_ganador,
        extractos=7,
        lineas=14,
        registros=98,
        jugadas=14,
        apostado=980.0,
        premios=1,
        premiado=100.0,
    )

    assert detalle_ganador["maquina_real"] == 23382

    assert detalle_ganador["n_apues"] == 2153771630


def test_premio_cupon_ganador(detalle_ganador):

    premios = obtener_premios(detalle_ganador)

    assert len(premios) == 1

    premio = premios[0]

    assert premio["premio_id"] == 889616

    assert premio["quiniela_exp_id"] == 101398082

    assert premio["tipo_jugada"] == "aprox_3"

    assert premio["numero_apostado"] == "442"

    assert premio["numero_resultado"] == "8441"

    assert premio["orden_resultado"] == 1

    assert premio["cifras_acertadas"] == 3

    assert premio["multiplicador"] == 10

    verificar_importe(
        premio["importe_apostado"],
        10.0,
    )

    verificar_importe(
        premio["importe_premiado"],
        100.0,
    )


def test_ubicacion_premio_ganador(detalle_ganador):

    jugadas_ganadoras = [
        jugada
        for jugada in detalle_ganador["jugadas"]
        if jugada["tiene_premio"]
    ]

    assert len(jugadas_ganadoras) == 1

    jugada = jugadas_ganadoras[0]

    assert jugada["linea"] == 13
    assert jugada["numero_apostado"] == "442"

    extractos_ganadores = [
        extracto
        for extracto in jugada["extractos"]
        if extracto["tiene_premio"]
    ]

    assert len(extractos_ganadores) == 1

    assert (
        extractos_ganadores[0]["codigo_extracto"]
        == 52
    )


# =========================================================
# CUPÓN CON REDOBLONAS
# =========================================================

def test_cupon_redoblona(detalle_redoblona):

    verificar_totales(
        detalle_redoblona,
        extractos=7,
        lineas=8,
        registros=56,
        jugadas=6,
        apostado=4200.0,
        premios=2,
        premiado=56000.0,
    )

    assert detalle_redoblona["maquina_real"] == 23399

    assert detalle_redoblona["n_apues"] == 2153791531

    assert detalle_redoblona["codigos_extractos"] == [
        3, 4, 5, 34, 43, 47, 59,
    ]


def test_agrupacion_redoblonas(detalle_redoblona):

    tipos = Counter(
        jugada["tipo_jugada"]
        for jugada in detalle_redoblona["jugadas"]
    )

    assert tipos == {
        "normal": 4,
        "redoblona": 2,
    }

    redoblonas = [
        jugada
        for jugada in detalle_redoblona["jugadas"]
        if jugada["tipo_jugada"] == "redoblona"
    ]

    assert [
        (
            jugada["linea"],
            jugada["linea_detalle"],
            jugada["numero_apostado"],
        )
        for jugada in redoblonas
    ] == [
        (5, 6, "72/58"),
        (7, 8, "58/72"),
    ]

    for jugada in redoblonas:

        assert jugada["cantidad_extractos"] == 7

        verificar_importe(
            jugada["importe_apostado"],
            700.0,
        )


def test_alcance_efectivo_redoblona(detalle_redoblona):

    for jugada in detalle_redoblona["jugadas"]:

        if jugada["tipo_jugada"] != "redoblona":
            continue

        for extracto in jugada["extractos"]:

            base = extracto["base"]
            detalle = extracto["detalle"]

            assert base["alcance_desde"] == 0
            assert base["alcance_hasta"] == 1

            assert detalle["alcance_desde"] == 0
            assert detalle["alcance_hasta"] == 10

            assert detalle["alcance_efectivo_desde"] == 2
            assert detalle["alcance_efectivo_hasta"] == 11


def test_premios_cupon_redoblona(detalle_redoblona):

    premios = {
        premio["premio_id"]: premio
        for premio in obtener_premios(
            detalle_redoblona
        )
    }

    assert set(premios) == {
        899735,
        899736,
    }

    normal = premios[899735]
    redoblona = premios[899736]

    assert normal["tipo_jugada"] == "normal"

    assert normal["quiniela_exp_id"] == 101801205

    verificar_importe(
        normal["importe_premiado"],
        7000.0,
    )

    assert redoblona["tipo_jugada"] == "redoblona"

    assert redoblona["quiniela_exp_id"] == 101801206

    assert (
        redoblona["quiniela_exp_id_redoblona"]
        == 101801207
    )

    assert redoblona["numero_apostado"] == "72/58"

    assert redoblona["numero_resultado"] == "4858"

    assert redoblona["orden_resultado"] == 2

    verificar_importe(
        redoblona["premio_base_redoblona"],
        7000.0,
    )

    verificar_importe(
        redoblona["importe_premiado"],
        49000.0,
    )


def test_extracto_ganador_redoblona(detalle_redoblona):

    ganadores = [
        extracto
        for extracto in detalle_redoblona["extractos"]
        if extracto["tiene_premio"]
    ]

    assert len(ganadores) == 1

    assert ganadores[0]["codigo_extracto"] == 47

    assert ganadores[0]["cantidad_premios"] == 2

    verificar_importe(
        ganadores[0]["importe_premiado"],
        56000.0,
    )


# =========================================================
# CUPÓN ANULADO
# =========================================================

def test_cupon_anulado(detalle_anulado):

    verificar_totales(
        detalle_anulado,
        extractos=6,
        lineas=3,
        registros=18,
        jugadas=3,
        apostado=3000.0,
        premios=0,
        premiado=0.0,
    )

    assert detalle_anulado["estado"] == "A"

    assert detalle_anulado["anulado"] is True

    assert detalle_anulado["maquina_real"] == 23443

    assert detalle_anulado["n_apues"] == 2153824311

    assert detalle_anulado["codigos_extractos"] == [
        3, 4, 5, 34, 43, 59,
    ]


def test_anulado_sin_premios(detalle_anulado):

    assert obtener_premios(detalle_anulado) == []

    for extracto in detalle_anulado["extractos"]:

        assert extracto["tiene_premio"] is False
        assert extracto["cantidad_premios"] == 0
        assert extracto["importe_premiado"] == 0.0

    for jugada in detalle_anulado["jugadas"]:

        assert jugada["tiene_premio"] is False
        assert jugada["cantidad_premios"] == 0
        assert jugada["importe_premiado"] == 0.0

        for extracto in jugada["extractos"]:

            assert extracto["premios"] == []
            assert extracto["tiene_premio"] is False
            assert extracto["cantidad_premios"] == 0
            assert extracto["importe_premiado"] == 0.0


# =========================================================
# CONSISTENCIA DE AGRUPACIÓN
# =========================================================

def test_cantidad_extractos(detalle_cupon):

    codigos = [
        extracto["codigo_extracto"]
        for extracto in detalle_cupon["extractos"]
    ]

    assert len(codigos) == len(set(codigos))

    assert sorted(codigos) == (
        detalle_cupon["codigos_extractos"]
    )

    assert len(codigos) == (
        detalle_cupon["cantidad_extractos"]
    )


def test_cantidad_jugadas(detalle_cupon):

    assert len(detalle_cupon["jugadas"]) == (
        detalle_cupon["cantidad_jugadas"]
    )


def test_registros_sin_duplicados(detalle_cupon):

    registros = obtener_registros(detalle_cupon)

    ids = [
        registro["registro_id"]
        for registro in registros
    ]

    assert len(ids) == len(set(ids)), (
        "Se encontraron registros de apuestas duplicados"
    )

    assert len(ids) == (
        detalle_cupon["cantidad_registros"]
    )


def test_cantidad_lineas(detalle_cupon):

    lineas = {
        registro["linea"]
        for registro in obtener_registros(
            detalle_cupon
        )
    }

    assert len(lineas) == (
        detalle_cupon["cantidad_lineas"]
    )


def test_registros_por_extracto(detalle_cupon):

    registros = Counter()

    for jugada in detalle_cupon["jugadas"]:

        for extracto in jugada["extractos"]:

            codigo = extracto["codigo_extracto"]

            registros[codigo] += 1

            if extracto["detalle"] is not None:

                registros[codigo] += 1

    esperados = {
        extracto["codigo_extracto"]:
        extracto["cantidad_registros"]
        for extracto in detalle_cupon["extractos"]
    }

    assert dict(registros) == esperados


def test_premios_sin_duplicados(detalle_cupon):

    premios = obtener_premios(detalle_cupon)

    ids = [
        premio["premio_id"]
        for premio in premios
    ]

    assert len(ids) == len(set(ids)), (
        "Se encontraron premios duplicados"
    )

    assert len(ids) == (
        detalle_cupon["cantidad_premios"]
    )


def test_asociacion_premios_apuestas(detalle_cupon):

    for jugada in detalle_cupon["jugadas"]:

        for extracto in jugada["extractos"]:

            base = extracto["base"]
            detalle = extracto["detalle"]

            for premio in extracto["premios"]:

                assert premio["quiniela_exp_id"] == (
                    base["registro_id"]
                )

                if premio["tipo_jugada"] == "redoblona":

                    assert detalle is not None

                    assert (
                        premio["quiniela_exp_id_redoblona"]
                        == detalle["registro_id"]
                    )


# =========================================================
# CONSISTENCIA ECONÓMICA
# =========================================================

def test_total_apostado_por_extractos(detalle_cupon):

    total = sum(
        extracto["importe_apostado"]
        for extracto in detalle_cupon["extractos"]
    )

    verificar_importe(
        total,
        detalle_cupon["importe_apostado"],
    )


def test_total_apostado_por_jugadas(detalle_cupon):

    total = sum(
        jugada["importe_apostado"]
        for jugada in detalle_cupon["jugadas"]
    )

    verificar_importe(
        total,
        detalle_cupon["importe_apostado"],
    )


def test_total_premiado_por_extractos(detalle_cupon):

    total = sum(
        extracto["importe_premiado"]
        for extracto in detalle_cupon["extractos"]
    )

    verificar_importe(
        total,
        detalle_cupon["importe_premiado"],
    )


def test_total_premiado_por_jugadas(detalle_cupon):

    total = sum(
        jugada["importe_premiado"]
        for jugada in detalle_cupon["jugadas"]
    )

    verificar_importe(
        total,
        detalle_cupon["importe_premiado"],
    )


def test_total_premios_individuales(detalle_cupon):

    premios = obtener_premios(detalle_cupon)

    total = sum(
        premio["importe_premiado"]
        for premio in premios
    )

    verificar_importe(
        total,
        detalle_cupon["importe_premiado"],
    )


def test_totales_internos_jugadas(detalle_cupon):

    for jugada in detalle_cupon["jugadas"]:

        extractos = jugada["extractos"]

        verificar_importe(
            sum(
                extracto["importe_apostado"]
                for extracto in extractos
            ),
            jugada["importe_apostado"],
        )

        verificar_importe(
            sum(
                extracto["importe_premiado"]
                for extracto in extractos
            ),
            jugada["importe_premiado"],
        )

        assert sum(
            extracto["cantidad_premios"]
            for extracto in extractos
        ) == jugada["cantidad_premios"]

        for extracto in extractos:

            verificar_importe(
                sum(
                    premio["importe_premiado"]
                    for premio in extracto["premios"]
                ),
                extracto["importe_premiado"],
            )


def test_totales_cruzados_por_extracto(detalle_cupon):

    for resumen in detalle_cupon["extractos"]:

        codigo = resumen["codigo_extracto"]

        extractos = [
            extracto
            for jugada in detalle_cupon["jugadas"]
            for extracto in jugada["extractos"]
            if extracto["codigo_extracto"] == codigo
        ]

        verificar_importe(
            sum(
                extracto["importe_apostado"]
                for extracto in extractos
            ),
            resumen["importe_apostado"],
        )

        verificar_importe(
            sum(
                extracto["importe_premiado"]
                for extracto in extractos
            ),
            resumen["importe_premiado"],
        )

        assert sum(
            extracto["cantidad_premios"]
            for extracto in extractos
        ) == resumen["cantidad_premios"]


# =========================================================
# CONSISTENCIA ENTRE LISTADO Y DETALLE
# =========================================================

def test_consistencia_listado_detalle(
    detalle_admin_client,
    detalle_cupon,
):

    response = detalle_admin_client.get(
        ENDPOINT_LISTADO,
        params={
            "fecha_desde": detalle_cupon["fecha_sorteo"],
            "turno": detalle_cupon["turno"],
            "agencia": detalle_cupon["agencia"],
            "subagencia": detalle_cupon["subagencia"],
            "maquina": detalle_cupon["maquina"],
            "numero_cupon": detalle_cupon["numero_cupon"],
            "anulados": detalle_cupon["anulado"],
            "sin_paginacion": True,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["cantidad_cupones"] == 1

    listado = data["cupones"][0]

    campos = (
        *CAMPOS_IDENTIDAD,
        "maquina_real",
        "n_apues",
        "numeros_apuesta",
        "fecha_emision",
        "hora_emision",
        "anulado",
        "codigos_extractos",
        "cantidad_extractos",
        "cantidad_lineas",
        "cantidad_registros",
        "cantidad_premios",
        "tiene_premio",
    )

    for campo in campos:

        assert listado[campo] == detalle_cupon[campo], (
            f"Inconsistencia en el campo {campo}"
        )

    verificar_importe(
        listado["importe_apostado"],
        detalle_cupon["importe_apostado"],
    )

    verificar_importe(
        listado["importe_premiado"],
        detalle_cupon["importe_premiado"],
    )


def test_detalle_completo_desde_listado_filtrado(
    detalle_admin_client,
):

    response = detalle_admin_client.get(
        ENDPOINT_LISTADO,
        params={
            "fecha_desde": FECHA,
            "turno": "PV",
            "agencia": 97,
            "subagencia": 1,
            "maquina": 1,
            "numero_cupon": 3640,
            "codigo_extracto": 50,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["cantidad_cupones"] == 1

    cupon = data["cupones"][0]

    assert cupon["cantidad_extractos"] == 1
    assert cupon["importe_apostado"] == 140.0
    assert cupon["importe_premiado"] == 0.0

    identidad = {
        campo: cupon[campo]
        for campo in CAMPOS_IDENTIDAD
    }

    detalle = consultar_detalle(
        detalle_admin_client,
        identidad,
    )

    assert detalle["cantidad_extractos"] == 7
    assert detalle["cantidad_registros"] == 98

    verificar_importe(
        detalle["importe_apostado"],
        980.0,
    )

    verificar_importe(
        detalle["importe_premiado"],
        100.0,
    )


# =========================================================
# CUPÓN INEXISTENTE
# =========================================================

def test_cupon_inexistente(detalle_admin_client):

    response = detalle_admin_client.get(
        ENDPOINT,
        params={
            **CUPON_NORMAL,
            "numero_cupon": 999999,
        },
    )

    verificar_error_http(
        response,
        status=404,
        code="not_found",
        message="El recurso solicitado no existe.",
    )


def test_cupon_estado_incorrecto(detalle_admin_client):

    response = detalle_admin_client.get(
        ENDPOINT,
        params={
            **CUPON_NORMAL,
            "estado": "A",
        },
    )

    verificar_error_http(
        response,
        status=404,
        code="not_found",
        message="El recurso solicitado no existe.",
    )


# =========================================================
# VALIDACIÓN DE FECHAS
# =========================================================

@pytest.mark.parametrize(
    "fecha",
    [
        20261032,
        20261301,
        20260230,
        202610,
        0,
        -20261021,
    ],
)
def test_fecha_invalida(
    detalle_admin_client,
    fecha,
):

    response = detalle_admin_client.get(
        ENDPOINT,
        params={
            **CUPON_NORMAL,
            "fecha_sorteo": fecha,
        },
    )

    verificar_error_http(
        response,
        status=422,
        code="validation_error",
        message="La solicitud contiene datos inválidos.",
    )


# =========================================================
# VALIDACIÓN DE PARÁMETROS
# =========================================================

@pytest.mark.parametrize(
    "campo,valor,tipo",
    [
        ("turno", "X", "literal_error"),
        ("turno", "INVALIDO", "literal_error"),
        ("estado", "X", "literal_error"),
        ("estado", "INVALIDO", "literal_error"),
        ("agencia", -1, "greater_than_equal"),
        ("subagencia", -1, "greater_than_equal"),
        ("maquina", -1, "greater_than_equal"),
        ("numero_cupon", -1, "greater_than_equal"),
        ("fecha_sorteo", "ABC", "int_parsing"),
        ("agencia", "ABC", "int_parsing"),
        ("subagencia", "ABC", "int_parsing"),
        ("maquina", "ABC", "int_parsing"),
        ("numero_cupon", "ABC", "int_parsing"),
    ],
)
def test_parametros_invalidos(
    detalle_admin_client,
    campo,
    valor,
    tipo,
):

    response = detalle_admin_client.get(
        ENDPOINT,
        params={
            **CUPON_NORMAL,
            campo: valor,
        },
    )

    verificar_error_parametro(
        response,
        campo,
        tipo,
    )


@pytest.mark.parametrize(
    "campo",
    CAMPOS_IDENTIDAD,
)
def test_parametros_obligatorios(
    detalle_admin_client,
    campo,
):

    params = {
        clave: valor
        for clave, valor in CUPON_NORMAL.items()
        if clave != campo
    }

    response = detalle_admin_client.get(
        ENDPOINT,
        params=params,
    )

    verificar_error_parametro(
        response,
        campo,
        "missing",
    )


def test_consulta_sin_parametros(detalle_admin_client):

    response = detalle_admin_client.get(
        ENDPOINT,
    )

    assert response.status_code == 422

    data = response.json()

    campos_faltantes = {
        error["loc"][-1]
        for error in data["detail"]
        if error["type"] == "missing"
    }

    assert campos_faltantes == set(
        CAMPOS_IDENTIDAD
    )


# =========================================================
# SEGURIDAD
# =========================================================

def test_consulta_sin_token(client):

    response = client.get(
        ENDPOINT,
        params=CUPON_NORMAL,
    )

    verificar_error_http(
        response,
        status=401,
        code="authentication_required",
        message=(
            "Se requiere un token de autenticación válido"
        ),
    )


def test_consulta_token_invalido(client):

    response = client.get(
        ENDPOINT,
        params=CUPON_NORMAL,
        headers={
            "Authorization": "Bearer token_invalido",
        },
    )

    verificar_error_http(
        response,
        status=401,
        code="invalid_token",
        message="Token inválido o expirado",
    )


def test_acceso_administrador(detalle_admin_client):

    data = consultar_detalle(
        detalle_admin_client,
        CUPON_NORMAL,
    )

    assert data["numero_cupon"] == 110


def test_acceso_operador(operator_client):

    data = consultar_detalle(
        operator_client,
        CUPON_NORMAL,
    )

    assert data["numero_cupon"] == 110


# =========================================================
# ESTABILIDAD DE LA CONSULTA
# =========================================================

def test_consultas_repetidas(detalle_admin_client):

    primera = consultar_detalle(
        detalle_admin_client,
        CUPON_REDOBLONA,
    )

    segunda = consultar_detalle(
        detalle_admin_client,
        CUPON_REDOBLONA,
    )

    assert primera == segunda
from collections import defaultdict
from decimal import Decimal

from fastapi import HTTPException

from app.database import get_connection

from app.repositories.cupones_repository import (
    obtener_cupones,
    obtener_detalle_cupon,
    LimiteConsultaCuponesError,
)

from app.services.premios_service import limpiar_numero

from app.services.redoblona_service import (
    marcar_redoblonas_por_patron,
    ajustar_rango_detalle_redoblona,
)


def _convertir_importe(valor) -> Decimal:

    return (
        Decimal(str(valor or 0))
        / Decimal("100")
    )


def _importe_json(valor: Decimal) -> float:

    return float(
        valor.quantize(Decimal("0.01"))
    )


def listar_cupones(
    fecha_desde: int,
    fecha_hasta: int,
    turno: str | None = None,
    pagina: int = 1,
    limite: int = 20,
    agencia: int | None = None,
    subagencia: int | None = None,
    maquina: int | None = None,
    numero_cupon: int | None = None,
    codigo_extracto: int | None = None,
    solo_ganadores: bool = False,
    anulados: bool = False,
    sin_paginacion: bool = False,
) -> dict:
    """
    Consulta cupones aplicando los filtros solicitados,
    con paginación opcional y control de consultas masivas.
    """

    conn = get_connection()

    try:
        return obtener_cupones(
            conn=conn,
            fecha_desde=fecha_desde,
            fecha_hasta=fecha_hasta,
            turno=turno,
            pagina=pagina,
            limite=limite,
            agencia=agencia,
            subagencia=subagencia,
            maquina=maquina,
            numero_cupon=numero_cupon,
            codigo_extracto=codigo_extracto,
            solo_ganadores=solo_ganadores,
            anulados=anulados,
            sin_paginacion=sin_paginacion,
        )

    except LimiteConsultaCuponesError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    finally:
        conn.close()


def _normalizar_apuestas_detalle(
    apuestas: list[dict],
) -> list[dict]:

    normalizadas = []

    for registro in apuestas:

        apuesta = dict(registro)

        apuesta["c_nroapos"] = limpiar_numero(
            apuesta["c_nroapos"]
        )

        apuesta["n_impapos"] = Decimal(
            str(apuesta["n_impapos"] or 0)
        ).quantize(Decimal("0.01"))

        apuesta["n_alcdes"] = int(
            apuesta["n_alcdes"] or 0
        )

        apuesta["n_alchas"] = int(
            apuesta["n_alchas"] or 0
        )

        apuesta["es_redoblona_base"] = bool(
            apuesta["es_redoblona_base"]
        )

        apuesta["es_redoblona_detalle"] = bool(
            apuesta["es_redoblona_detalle"]
        )

        normalizadas.append(apuesta)

    return marcar_redoblonas_por_patron(
        normalizadas
    )


def _serializar_premio(
    premio: dict,
) -> dict:

    premio_base = premio["premio_base_redoblona"]

    return {
        "premio_id": premio["premio_id"],

        "quiniela_exp_id": (
            premio["quiniela_exp_id"]
        ),

        "quiniela_exp_id_redoblona": (
            premio["quiniela_exp_id_redoblona"]
        ),

        "tipo_jugada": premio["tipo_jugada"],

        "numero_apostado": (
            premio["numero_apostado"]
        ),

        "numero_resultado": (
            premio["numero_resultado"]
        ),

        "orden_resultado": (
            premio["orden_resultado"]
        ),

        "cifras_acertadas": (
            premio["cifras_acertadas"]
        ),

        "multiplicador": premio["multiplicador"],

        "importe_apostado": _importe_json(
            _convertir_importe(
                premio["importe_apostado"]
            )
        ),

        "premio_base_redoblona": (
            _importe_json(
                _convertir_importe(premio_base)
            )
            if premio_base is not None
            else None
        ),

        "importe_premiado": _importe_json(
            _convertir_importe(
                premio["premio_total"]
            )
        ),
    }

def _construir_linea(
    apuesta: dict,
) -> dict:

    return {
        "registro_id": apuesta["id"],
        "linea": apuesta["n_linea"],
        "numero": apuesta["c_nroapos"],
        "cantidad_cifras": len(
            apuesta["c_nroapos"]
        ),
        "alcance_desde": apuesta["n_alcdes"],
        "alcance_hasta": apuesta["n_alchas"],
    }

def _construir_jugadas(
    apuestas: list[dict],
    premios_por_apuesta: dict,
) -> list[dict]:

    jugadas = {}

    detalles_por_grupo = {
        (
            apuesta["n_codext"],
            apuesta["redoblona_grupo"],
        ): apuesta

        for apuesta in apuestas

        if apuesta["es_redoblona_detalle"]
        and apuesta["redoblona_grupo"] is not None
    }

    detalles_asociados = set()

    for apuesta in apuestas:

        if not apuesta["es_redoblona_base"]:
            continue

        detalle = detalles_por_grupo.get(
            (
                apuesta["n_codext"],
                apuesta["redoblona_grupo"],
            )
        )

        if detalle is not None:
            detalles_asociados.add(detalle["id"])

    for apuesta in apuestas:

        if apuesta["id"] in detalles_asociados:
            continue

        detalle = None

        if apuesta["es_redoblona_base"]:

            detalle = detalles_por_grupo.get(
                (
                    apuesta["n_codext"],
                    apuesta["redoblona_grupo"],
                )
            )

        tipo = (
            "redoblona"
            if detalle is not None
            else "normal"
        )

        if detalle is not None:

            clave = (
                tipo,
                apuesta["n_linea"],
                apuesta["c_nroapos"],
                apuesta["n_alcdes"],
                apuesta["n_alchas"],
                detalle["n_linea"],
                detalle["c_nroapos"],
                detalle["n_alcdes"],
                detalle["n_alchas"],
            )

        else:

            clave = (
                tipo,
                apuesta["n_linea"],
                apuesta["c_nroapos"],
                apuesta["n_alcdes"],
                apuesta["n_alchas"],
            )

        if clave not in jugadas:

            jugadas[clave] = {
                "tipo_jugada": tipo,

                "linea": apuesta["n_linea"],

                "linea_detalle": (
                    detalle["n_linea"]
                    if detalle is not None
                    else None
                ),

                "numero_apostado": (
                    f"{apuesta['c_nroapos']}/"
                    f"{detalle['c_nroapos']}"
                    if detalle is not None
                    else apuesta["c_nroapos"]
                ),

                "importe_apostado": Decimal("0.00"),

                "importe_premiado": Decimal("0.00"),

                "cantidad_premios": 0,

                "extractos": [],
            }

        jugada = jugadas[clave]

        premios = premios_por_apuesta.get(
            apuesta["id"],
            [],
        )

        importe_apostado = _convertir_importe(
            apuesta["n_impapos"]
        )

        if detalle is not None:

            importe_apostado += _convertir_importe(
                detalle["n_impapos"]
            )

        importe_premiado = sum(
            (
                _convertir_importe(
                    premio["premio_total"]
                )
                for premio in premios
            ),
            Decimal("0.00"),
        )

        registro_extracto = {
            "codigo_extracto": apuesta["n_codext"],

            "codigo_loteria": apuesta["n_codlot"],

            "nombre_extracto": (
                apuesta["nombre_extracto"]
            ),

            "provincia": apuesta["provincia"],

            "base": _construir_linea(apuesta),

            "detalle": None,

            "importe_apostado": _importe_json(
                importe_apostado
            ),

            "importe_premiado": _importe_json(
                importe_premiado
            ),

            "tiene_premio": bool(premios),

            "cantidad_premios": len(premios),

            "premios": [
                _serializar_premio(premio)
                for premio in premios
            ],
        }

        if detalle is not None:

            desde, hasta = (
                ajustar_rango_detalle_redoblona(
                    apuesta["n_alcdes"],
                    apuesta["n_alchas"],
                    detalle["n_alcdes"],
                    detalle["n_alchas"],
                )
            )

            registro_extracto["detalle"] = {
                **_construir_linea(detalle),
                "alcance_efectivo_desde": desde,
                "alcance_efectivo_hasta": hasta,
            }

        jugada["extractos"].append(
            registro_extracto
        )

        jugada["importe_apostado"] += (
            importe_apostado
        )

        jugada["importe_premiado"] += (
            importe_premiado
        )

        jugada["cantidad_premios"] += len(
            premios
        )

    resultado = []

    for jugada in jugadas.values():

        jugada["extractos"].sort(
            key=lambda item: (
                item["codigo_extracto"],
                item["base"]["registro_id"],
            )
        )

        jugada["cantidad_extractos"] = len({
            item["codigo_extracto"]
            for item in jugada["extractos"]
        })

        jugada["tiene_premio"] = (
            jugada["cantidad_premios"] > 0
        )

        jugada["importe_apostado"] = _importe_json(
            jugada["importe_apostado"]
        )

        jugada["importe_premiado"] = _importe_json(
            jugada["importe_premiado"]
        )

        resultado.append(jugada)

    return sorted(
        resultado,
        key=lambda item: (
            item["linea"],
            item["numero_apostado"],
        ),
    )

def _construir_extractos(
    apuestas: list[dict],
    premios_por_apuesta: dict,
) -> list[dict]:

    extractos = {}

    for apuesta in apuestas:

        codigo = apuesta["n_codext"]

        if codigo not in extractos:

            extractos[codigo] = {
                "codigo_extracto": codigo,

                "codigo_loteria": (
                    apuesta["n_codlot"]
                ),

                "nombre_extracto": (
                    apuesta["nombre_extracto"]
                ),

                "provincia": apuesta["provincia"],

                "cantidad_registros": 0,

                "cantidad_premios": 0,

                "importe_apostado": Decimal("0.00"),

                "importe_premiado": Decimal("0.00"),
            }

        extracto = extractos[codigo]

        premios = premios_por_apuesta.get(
            apuesta["id"],
            [],
        )

        extracto["cantidad_registros"] += 1

        extracto["cantidad_premios"] += len(
            premios
        )

        extracto["importe_apostado"] += (
            _convertir_importe(
                apuesta["n_impapos"]
            )
        )

        extracto["importe_premiado"] += sum(
            (
                _convertir_importe(
                    premio["premio_total"]
                )
                for premio in premios
            ),
            Decimal("0.00"),
        )

    resultado = []

    for extracto in extractos.values():

        extracto["tiene_premio"] = (
            extracto["cantidad_premios"] > 0
        )

        extracto["importe_apostado"] = _importe_json(
            extracto["importe_apostado"]
        )

        extracto["importe_premiado"] = _importe_json(
            extracto["importe_premiado"]
        )

        resultado.append(extracto)

    return sorted(
        resultado,
        key=lambda item: item["codigo_extracto"],
    )
    
def consultar_detalle_cupon(
    fecha_sorteo: int,
    turno: str,
    agencia: int,
    subagencia: int,
    maquina: int,
    numero_cupon: int,
    estado: str,
) -> dict:

    conn = get_connection()

    try:

        conn.set_session(
            isolation_level="REPEATABLE READ",
            readonly=True,
            autocommit=False,
        )

        datos = obtener_detalle_cupon(
            conn=conn,
            fecha_sorteo=fecha_sorteo,
            turno=turno,
            agencia=agencia,
            subagencia=subagencia,
            maquina=maquina,
            numero_cupon=numero_cupon,
            estado=estado,
        )

    finally:

        conn.close()

    if datos is None:

        raise HTTPException(
            status_code=404,
            detail="Cupón no encontrado",
        )

    apuestas = _normalizar_apuestas_detalle(
        datos["apuestas"]
    )

    premios = (
        datos["premios"]
        if estado == "N"
        else []
    )

    premios_por_apuesta = defaultdict(list)

    for premio in premios:

        premios_por_apuesta[
            premio["quiniela_exp_id"]
        ].append(premio)

    jugadas = _construir_jugadas(
        apuestas,
        premios_por_apuesta,
    )

    extractos = _construir_extractos(
        apuestas,
        premios_por_apuesta,
    )

    importe_apostado = sum(
        (
            _convertir_importe(
                apuesta["n_impapos"]
            )
            for apuesta in apuestas
        ),
        Decimal("0.00"),
    )

    importe_premiado = sum(
        (
            _convertir_importe(
                premio["premio_total"]
            )
            for premio in premios
        ),
        Decimal("0.00"),
    )

    numeros_apuesta = sorted({
        apuesta["n_apues"]
        for apuesta in apuestas
        if apuesta["n_apues"] is not None
    })

    codigos_extractos = sorted({
        apuesta["n_codext"]
        for apuesta in apuestas
    })

    maquinas_reales = [
        apuesta["n_maqre"]
        for apuesta in apuestas
        if apuesta["n_maqre"] is not None
    ]

    fechas_emision = [
        apuesta["n_femis"]
        for apuesta in apuestas
        if apuesta["n_femis"] is not None
    ]

    horas_emision = [
        apuesta["c_hemis"]
        for apuesta in apuestas
        if apuesta["c_hemis"] is not None
    ]

    return {
        "fecha_sorteo": fecha_sorteo,

        "turno": turno,

        "agencia": agencia,

        "subagencia": subagencia,

        "maquina": maquina,

        "maquina_real": min(
            maquinas_reales,
            default=None,
        ),

        "numero_cupon": numero_cupon,

        "n_apues": (
            numeros_apuesta[0]
            if len(numeros_apuesta) == 1
            else None
        ),

        "numeros_apuesta": numeros_apuesta,

        "fecha_emision": min(
            fechas_emision,
            default=None,
        ),

        "hora_emision": (
            min(horas_emision).isoformat()
            if horas_emision
            else None
        ),

        "estado": estado,

        "anulado": estado == "A",

        "codigos_extractos": codigos_extractos,

        "cantidad_extractos": len(
            codigos_extractos
        ),

        "cantidad_lineas": len({
            apuesta["n_linea"]
            for apuesta in apuestas
        }),

        "cantidad_registros": len(apuestas),

        "cantidad_jugadas": len(jugadas),

        "importe_apostado": _importe_json(
            importe_apostado
        ),

        "tiene_premio": bool(premios),

        "cantidad_premios": len(premios),

        "importe_premiado": _importe_json(
            importe_premiado
        ),

        "extractos": extractos,

        "jugadas": jugadas,
    }
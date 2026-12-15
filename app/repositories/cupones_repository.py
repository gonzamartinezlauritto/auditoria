
from decimal import Decimal

from psycopg2.extensions import connection
from psycopg2.extras import RealDictCursor


MAX_CUPONES_SIN_PAGINACION = 10_000


class LimiteConsultaCuponesError(Exception):
    """La consulta supera el máximo permitido sin paginación."""


def obtener_cupones(
    conn: connection,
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

    # --------------------------------------------------
    # 1. VALIDACIONES
    # --------------------------------------------------

    if pagina < 1:
        raise ValueError(
            "La página debe ser mayor o igual a 1"
        )

    if limite < 1 or limite > 100:
        raise ValueError(
            "El límite debe estar entre 1 y 100"
        )

    if anulados and solo_ganadores:
        raise ValueError(
            "No se pueden consultar anulados "
            "y ganadores simultáneamente"
        )

    if sin_paginacion:
        if agencia is None and numero_cupon is None:
            raise ValueError(
                "Debe informar agencia o numero_cupon"
            )

        if pagina != 1:
            raise ValueError(
                "La consulta sin paginación requiere pagina 1"
            )

    # --------------------------------------------------
    # 2. PAGINACIÓN
    # --------------------------------------------------

    limite_efectivo = (
        MAX_CUPONES_SIN_PAGINACION
        if sin_paginacion
        else limite
    )

    offset = (
        0
        if sin_paginacion
        else (pagina - 1) * limite
    )

    # --------------------------------------------------
    # 3. CONDICIONES DINÁMICAS
    # --------------------------------------------------

    condiciones = [
        (
            "q.n_fsorteo BETWEEN "
            "%(fecha_desde)s AND %(fecha_hasta)s"
        ),
        "q.c_ecupon = %(estado)s",
        "COALESCE(q.n_nodef, 0) <> 1",
    ]

    parametros = {
        "fecha_desde": fecha_desde,
        "fecha_hasta": fecha_hasta,
        "estado": "A" if anulados else "N",
        "limite_consulta": limite_efectivo + 1,
        "offset": offset,
    }

    if turno is not None:
        condiciones.append(
            "q.c_tsorteo = %(turno)s"
        )
        parametros["turno"] = turno

    filtros = {
        "n_agent": ("agencia", agencia),
        "n_subag": ("subagencia", subagencia),
        "n_maqui": ("maquina", maquina),
        "n_cupon": ("numero_cupon", numero_cupon),
        "n_codext": ("codigo_extracto", codigo_extracto),
    }

    for columna, (nombre, valor) in filtros.items():

        if valor is not None:
            condiciones.append(
                f"q.{columna} = %({nombre})s"
            )

            parametros[nombre] = valor

    where_sql = " AND ".join(condiciones)

    # --------------------------------------------------
    # 4. FILTRO DE GANADORES
    # --------------------------------------------------

    having_sql = ""

    if solo_ganadores:

        having_sql = """
            HAVING BOOL_OR(
                EXISTS (
                    SELECT 1
                    FROM premios p
                    WHERE p.quiniela_exp_id = q.id
                      AND p.fecha_sorteo = q.n_fsorteo
                      AND p.codigo_extracto = q.n_codext
                      AND p.premio_total > 0
                )
            )
        """

    # --------------------------------------------------
    # 5. CONSULTA DE CUPONES ÚNICOS
    # --------------------------------------------------

    consulta_cupones = f"""
        SELECT
            q.n_fsorteo AS fecha_sorteo,
            TRIM(q.c_tsorteo) AS turno,

            q.n_agent AS agencia,
            q.n_subag AS subagencia,
            q.n_maqui AS maquina,

            MIN(q.n_maqre) AS maquina_real,

            q.n_cupon AS numero_cupon,

            MIN(q.n_femis) AS fecha_emision,
            MIN(q.c_hemis) AS hora_emision,

            ARRAY_AGG(
                DISTINCT q.n_apues
                ORDER BY q.n_apues
            ) AS numeros_apuesta,

            ARRAY_AGG(
                DISTINCT q.n_codext
                ORDER BY q.n_codext
            ) AS codigos_extractos,

            COUNT(
                DISTINCT q.n_codext
            ) AS cantidad_extractos,

            COUNT(
                DISTINCT q.n_linea
            ) AS cantidad_lineas,

            COUNT(*) AS cantidad_registros,

            COALESCE(
                SUM(q.n_impapos),
                0
            ) / 100 AS importe_apostado,

            q.c_ecupon AS estado,

            (q.c_ecupon = 'A') AS anulado

        FROM quiniela_exp q

        WHERE {where_sql}

        GROUP BY
            q.n_fsorteo,
            TRIM(q.c_tsorteo),
            q.n_agent,
            q.n_subag,
            q.n_maqui,
            q.n_cupon,
            q.c_ecupon

        {having_sql}

        ORDER BY
            fecha_sorteo,
            turno,
            agencia,
            subagencia,
            maquina,
            numero_cupon

        LIMIT %(limite_consulta)s
        OFFSET %(offset)s
    """

    # --------------------------------------------------
    # 6. EJECUCIÓN CONTROLADA
    # --------------------------------------------------

    with conn.cursor() as cur:
        cur.execute(
            "SET LOCAL statement_timeout = '30s'"
        )

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(
            consulta_cupones,
            parametros,
        )

        registros = [
            dict(fila)
            for fila in cur.fetchall()
        ]

    # --------------------------------------------------
    # 7. CONTROL DE PAGINACIÓN
    # --------------------------------------------------

    hay_mas = len(registros) > limite_efectivo

    if sin_paginacion and hay_mas:

        raise LimiteConsultaCuponesError(
            f"La consulta supera los "
            f"{MAX_CUPONES_SIN_PAGINACION} cupones. "
            "Reduzca el rango de fechas, aplique "
            "más filtros o utilice paginación."
        )

    registros = registros[:limite_efectivo]

    # --------------------------------------------------
    # 8. INICIALIZAR PREMIOS
    # --------------------------------------------------

    for registro in registros:

        registro["tiene_premio"] = False
        registro["cantidad_premios"] = 0
        registro["importe_premiado"] = 0.0

    # --------------------------------------------------
    # 9. CONSULTAR PREMIOS DE CUPONES SELECCIONADOS
    # --------------------------------------------------

    if registros and not anulados:

        parametros_premios = {
            "fechas": [
                r["fecha_sorteo"]
                for r in registros
            ],
            "turnos": [
                r["turno"]
                for r in registros
            ],
            "agencias": [
                r["agencia"]
                for r in registros
            ],
            "subagencias": [
                r["subagencia"]
                for r in registros
            ],
            "maquinas": [
                r["maquina"]
                for r in registros
            ],
            "cupones": [
                r["numero_cupon"]
                for r in registros
            ],
            "fecha_desde": fecha_desde,
            "fecha_hasta": fecha_hasta,
        }

        filtro_extracto = ""

        if codigo_extracto is not None:

            filtro_extracto = """
                AND q.n_codext = %(codigo_extracto)s
            """

            parametros_premios["codigo_extracto"] = (
                codigo_extracto
            )

        consulta_premios = f"""
            WITH cupones_seleccionados AS (

                SELECT *

                FROM UNNEST(
                    %(fechas)s::integer[],
                    %(turnos)s::text[],
                    %(agencias)s::integer[],
                    %(subagencias)s::integer[],
                    %(maquinas)s::integer[],
                    %(cupones)s::integer[]
                ) AS cs(
                    fecha_sorteo,
                    turno,
                    agencia,
                    subagencia,
                    maquina,
                    numero_cupon
                )
            )

            SELECT
                cs.fecha_sorteo,
                cs.turno,
                cs.agencia,
                cs.subagencia,
                cs.maquina,
                cs.numero_cupon,

                COUNT(p.id) AS cantidad_premios,

                COALESCE(
                    SUM(p.premio_total),
                    0
                ) / 100 AS importe_premiado

            FROM cupones_seleccionados cs

            INNER JOIN quiniela_exp q

                ON q.n_fsorteo = cs.fecha_sorteo

               AND TRIM(q.c_tsorteo) = cs.turno

               AND q.n_agent
                   IS NOT DISTINCT FROM cs.agencia

               AND q.n_subag
                   IS NOT DISTINCT FROM cs.subagencia

               AND q.n_maqui
                   IS NOT DISTINCT FROM cs.maquina

               AND q.n_cupon = cs.numero_cupon

            INNER JOIN premios p

                ON p.quiniela_exp_id = q.id

               AND p.fecha_sorteo = q.n_fsorteo

               AND p.codigo_extracto = q.n_codext

            WHERE q.n_fsorteo BETWEEN
                    %(fecha_desde)s AND %(fecha_hasta)s

              AND q.c_ecupon = 'N'

              AND COALESCE(q.n_nodef, 0) <> 1

              AND p.premio_total > 0

              {filtro_extracto}

            GROUP BY
                cs.fecha_sorteo,
                cs.turno,
                cs.agencia,
                cs.subagencia,
                cs.maquina,
                cs.numero_cupon
        """

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cur:

            cur.execute(
                consulta_premios,
                parametros_premios,
            )

            premios = [
                dict(fila)
                for fila in cur.fetchall()
            ]

        # ----------------------------------------------
        # 10. ASOCIAR PREMIOS AL CUPÓN
        # ----------------------------------------------

        def clave_cupon(registro: dict) -> tuple:

            return (
                registro["fecha_sorteo"],
                registro["turno"],
                registro["agencia"],
                registro["subagencia"],
                registro["maquina"],
                registro["numero_cupon"],
            )

        premios_por_cupon = {
            clave_cupon(premio): premio
            for premio in premios
        }

        for registro in registros:

            premio = premios_por_cupon.get(
                clave_cupon(registro)
            )

            if premio is not None:

                registro["tiene_premio"] = True

                registro["cantidad_premios"] = (
                    premio["cantidad_premios"]
                )

                registro["importe_premiado"] = (
                    premio["importe_premiado"]
                )

    # --------------------------------------------------
    # 11. CONVERSIÓN PARA JSON
    # --------------------------------------------------

    for registro in registros:

        for campo in (
            "importe_apostado",
            "importe_premiado",
        ):

            if isinstance(
                registro[campo],
                Decimal,
            ):

                registro[campo] = float(
                    registro[campo]
                )

        if registro["hora_emision"] is not None:

            registro["hora_emision"] = (
                registro["hora_emision"].isoformat()
            )

        # Compatibilidad parcial con la API anterior.

        numeros_apuesta = registro["numeros_apuesta"]

        codigos_extractos = registro["codigos_extractos"]

        registro["n_apues"] = (
            numeros_apuesta[0]
            if len(numeros_apuesta) == 1
            else None
        )

        registro["codigo_extracto"] = (
            codigos_extractos[0]
            if len(codigos_extractos) == 1
            else None
        )

    # --------------------------------------------------
    # 12. RESPUESTA FINAL
    # --------------------------------------------------

    return {
        "pagina": pagina,
        "limite": None if sin_paginacion else limite,
        "sin_paginacion": sin_paginacion,
        "cantidad_cupones": len(registros),
        "hay_mas": hay_mas,
        "cupones": registros,
    }

def obtener_detalle_cupon(
    conn: connection,
    fecha_sorteo: int,
    turno: str,
    agencia: int,
    subagencia: int,
    maquina: int,
    numero_cupon: int,
    estado: str,
) -> dict | None:

    """
    Recupera los registros originales y los premios
    asociados a un cupón específico.

    No realiza cálculos de premios ni modifica
    registros de la base de datos.
    """

    parametros = {
        "fecha_sorteo": fecha_sorteo,
        "turno": turno,
        "agencia": agencia,
        "subagencia": subagencia,
        "maquina": maquina,
        "numero_cupon": numero_cupon,
        "estado": estado,
    }

    # --------------------------------------------------
    # 1. RECUPERAR REGISTROS ORIGINALES DEL CUPÓN
    # --------------------------------------------------

    consulta_apuestas = """
        SELECT
            q.id,
            q.n_apues,
            q.n_maqre,
            q.n_agent,
            q.n_subag,
            q.n_maqui,
            q.n_cupon,
            q.n_linea,
            q.n_femis,
            q.c_hemis,
            q.c_ecupon,
            q.n_fsorteo,
            q.n_codlot,
            q.c_tsorteo,
            q.n_alcdes,
            q.n_alchas,
            q.c_nroapos,
            q.n_impapos,
            q.n_nodef,
            q.n_codext,

            COALESCE(
                q.es_redoblona_base,
                false
            ) AS es_redoblona_base,

            COALESCE(
                q.es_redoblona_detalle,
                false
            ) AS es_redoblona_detalle,

            q.linea_base_id,
            q.redoblona_grupo,

            e.nombre_extracto,
            e.provincia

        FROM quiniela_exp q

        LEFT JOIN extractos e
            ON e.codigo_extracto = q.n_codext

        WHERE q.n_fsorteo = %(fecha_sorteo)s
          AND TRIM(q.c_tsorteo) = %(turno)s
          AND q.n_agent = %(agencia)s
          AND q.n_subag = %(subagencia)s
          AND q.n_maqui = %(maquina)s
          AND q.n_cupon = %(numero_cupon)s
          AND q.c_ecupon = %(estado)s
          AND COALESCE(q.n_nodef, 0) <> 1

        ORDER BY
            q.n_codext,
            q.n_linea,
            q.id
    """

    # --------------------------------------------------
    # 2. EJECUCIÓN CONTROLADA
    # --------------------------------------------------

    with conn.cursor() as cur:

        cur.execute(
            "SET LOCAL statement_timeout = '30s'"
        )

    with conn.cursor(
        cursor_factory=RealDictCursor
    ) as cur:

        cur.execute(
            consulta_apuestas,
            parametros,
        )

        apuestas = [
            dict(fila)
            for fila in cur.fetchall()
        ]

    # --------------------------------------------------
    # 3. VALIDAR EXISTENCIA DEL CUPÓN
    # --------------------------------------------------

    if not apuestas:
        return None

    # --------------------------------------------------
    # 4. RECUPERAR PREMIOS ASOCIADOS
    # --------------------------------------------------

    premios = []

    if estado == "N":

        ids_apuestas = [
            apuesta["id"]
            for apuesta in apuestas
        ]

        consulta_premios = """
            SELECT
                p.id AS premio_id,
                p.quiniela_exp_id,
                p.quiniela_exp_id_redoblona,
                p.fecha_sorteo,
                p.codigo_extracto,
                p.numero_apostado,
                p.numero_resultado,
                p.orden_resultado,
                p.cifras_acertadas,
                p.importe_apostado,
                p.multiplicador,
                p.premio_base_redoblona,
                p.premio_total,
                p.tipo_jugada

            FROM premios p

            INNER JOIN quiniela_exp q
                ON q.id = p.quiniela_exp_id
               AND q.n_fsorteo = p.fecha_sorteo
               AND q.n_codext = p.codigo_extracto

            WHERE p.quiniela_exp_id = ANY(
                %(ids_apuestas)s::bigint[]
            )

              AND p.fecha_sorteo = %(fecha_sorteo)s
              AND p.premio_total > 0

            ORDER BY
                p.codigo_extracto,
                q.n_linea,
                p.id
        """

        with conn.cursor(
            cursor_factory=RealDictCursor
        ) as cur:

            cur.execute(
                consulta_premios,
                {
                    "ids_apuestas": ids_apuestas,
                    "fecha_sorteo": fecha_sorteo,
                },
            )

            premios = [
                dict(fila)
                for fila in cur.fetchall()
            ]

    # --------------------------------------------------
    # 5. DEVOLVER INFORMACIÓN ORIGINAL
    # --------------------------------------------------

    return {
        "apuestas": apuestas,
        "premios": premios,
    }


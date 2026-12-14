
API_DESCRIPTION = """
API para el proceso de auditoría de quiniela.

## Flujo recomendado

1. **Autenticación**
   - Iniciar sesión mediante `POST /auth/login`.
   - Utilizar el token JWT obtenido en los endpoints protegidos.

2. **Carga del EXP**
   - Procesar el archivo EXP correspondiente a la fecha y turno.
   - Turnos válidos: `PV`, `PR`, `M`, `V` y `N`.
   - Los registros pertenecientes a turnos no válidos son ignorados.

3. **Carga de extractos**
   - Cargar los resultados oficiales mediante `POST /extractos/cargar`.
   - Deben enviarse los **7 extractos juntos**.
   - Cada extracto debe contener exactamente **20 números**.

4. **Cálculo**
   - Ejecutar `POST /calculo/run`.
   - El cálculo se realiza con el EXP y los extractos cargados.
   - El DBF no participa en el cálculo propio del sistema.

5. **Carga del DBF**
   - Procesar el archivo DBF de aciertos oficiales.
   - Puede cargarse directamente o desde un archivo ZIP.

6. **Comparación**
   - Ejecutar `POST /comparacion/run`.
   - Se compara el resultado calculado por el sistema contra el DBF.
   - Se controlan aciertos totales, por extracto, cupones únicos y diferencias.

7. **Auditoría**
   - Consultar `GET /auditoria/estado`.
   - Permite conocer el estado del flujo por fecha y turno.

8. **Reporte**
   - Consultar `GET /reporte/control-aciertos`.
   - El backend entrega los datos consolidados.
   - La generación visual/PDF queda a cargo del frontend.

---

## Consulta de cupones

El endpoint `GET /cupones` permite consultar los cupones
registrados en el sistema mediante diferentes filtros.

### Funcionalidades

- Consulta por fecha y turno.
- Consulta por agencia, subagencia y máquina.
- Búsqueda por número de cupón.
- Consulta por código de extracto.
- Consulta de cupones normales y anulados.
- Consulta de cupones ganadores.
- Agrupación de cupones asociados a múltiples extractos.
- Consulta con paginación o sin paginación.

### Consulta con paginación

Es la modalidad predeterminada del endpoint.

- `sin_paginacion=false`.
- Página inicial: 1.
- Límite predeterminado: 20 cupones.
- Límite máximo: 100 cupones por página.
- El campo `hay_mas` indica si existen más resultados.

**Ejemplo:**

`GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&pagina=1&limite=20`

### Consulta sin paginación

Permite recuperar todos los cupones coincidentes
con los filtros solicitados.

- `sin_paginacion=true`.
- Requiere informar agencia o número de cupón.
- La página debe ser 1.
- El límite por página no se aplica.
- Máximo permitido: 10.000 cupones por consulta.
- Si se supera el máximo, devuelve HTTP 422.

**Ejemplo:**

`GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&sin_paginacion=true`

### Consulta de cupones anulados

`GET /cupones?fecha_desde=20261021&anulados=true`

### Consulta de cupones ganadores

`GET /cupones?fecha_desde=20261021&solo_ganadores=true`

### Agrupación de cupones

Cada cupón se devuelve agrupado por fecha de sorteo,
turno, agencia, subagencia, máquina, número de cupón
y estado.

Cuando un cupón participa en múltiples extractos,
estos se incluyen en el arreglo `codigos_extractos`,
evitando la duplicación del cupón en el listado.

La documentación detallada, los parámetros,
las restricciones y los ejemplos de respuestas
se encuentran en la sección **Consulta de Cupones**.

---

## Roles

### ADMIN

Acceso completo, incluyendo administración de usuarios.

### OPERADOR

Puede ejecutar el flujo operativo de auditoría
y realizar consultas de cupones.

### CONSULTA

Puede consultar estados, resultados, reportes y cupones.

---

## Autenticación

Los endpoints protegidos requieren:

`Authorization: Bearer <token>`
"""


OPENAPI_TAGS = [
    {
        "name": "Sistema",
        "description": (
            "Información general y estado de disponibilidad "
            "de la API."
        ),
    },
    {
        "name": "Auth",
        "description": (
            "Autenticación y generación de tokens JWT."
        ),
    },
    {
        "name": "Usuarios",
        "description": (
            "Administración de usuarios del sistema."
        ),
    },
    {
        "name": "EXP",
        "description": (
            "Carga y procesamiento de archivos EXP "
            "con apuestas."
        ),
    },
    {
        "name": "Extractos",
        "description": (
            "Carga y consulta de resultados oficiales "
            "de extractos."
        ),
    },
    {
        "name": "Cálculo",
        "description": (
            "Cálculo propio de premios y resumen "
            "de resultados."
        ),
    },
    {
        "name": "DBF",
        "description": (
            "Carga de archivos DBF con aciertos oficiales."
        ),
    },
    {
        "name": "Comparación",
        "description": (
            "Comparación entre resultados calculados y DBF."
        ),
    },
    {
        "name": "Auditoría",
        "description": (
            "Consulta del estado general del proceso "
            "de auditoría."
        ),
    },
    {
        "name": "Reporte",
        "description": (
            "Datos consolidados para el Control de Aciertos."
        ),
    },
    {
        "name": "Consulta de Cupones",
        "description": (
            "Consulta de cupones de Quiniela mediante filtros "
            "por fecha, turno, agencia, subagencia, máquina, "
            "número de cupón y extracto. "
            "Incluye paginación opcional, consulta de cupones "
            "ganadores y anulados, y agrupación de apuestas "
            "asociadas a múltiples extractos."
        ),
    },
]

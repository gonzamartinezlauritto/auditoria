
# ==========================================================
# DOCUMENTACIÓN SWAGGER - CONSULTA DE CUPONES
# Sistema de Auditoría de Quiniela
# ==========================================================


# ----------------------------------------------------------
# EJEMPLOS DE CUPONES
# ----------------------------------------------------------

CUPON_NORMAL_EXAMPLE = {
    "fecha_sorteo": 20261021,
    "turno": "PV",
    "agencia": 97,
    "subagencia": 0,
    "maquina": 2,
    "maquina_real": 23767,
    "numero_cupon": 7405,
    "fecha_emision": 20261021,
    "hora_emision": "08:53:00",
    "numeros_apuesta": [
        2153757836
    ],
    "codigos_extractos": [
        50, 51, 52, 53, 54, 55, 56
    ],
    "cantidad_extractos": 7,
    "cantidad_lineas": 6,
    "cantidad_registros": 42,
    "importe_apostado": 4200.0,
    "estado": "N",
    "anulado": False,
    "tiene_premio": False,
    "cantidad_premios": 0,
    "importe_premiado": 0.0,
    "n_apues": 2153757836,
    "codigo_extracto": None,
}


CUPON_UN_EXTRACTO_EXAMPLE = {
    "fecha_sorteo": 20261021,
    "turno": "PV",
    "agencia": 97,
    "subagencia": 0,
    "maquina": 2,
    "maquina_real": 23767,
    "numero_cupon": 7406,
    "fecha_emision": 20261021,
    "hora_emision": "08:53:00",
    "numeros_apuesta": [
        2153757880
    ],
    "codigos_extractos": [
        55
    ],
    "cantidad_extractos": 1,
    "cantidad_lineas": 2,
    "cantidad_registros": 2,
    "importe_apostado": 500.0,
    "estado": "N",
    "anulado": False,
    "tiene_premio": False,
    "cantidad_premios": 0,
    "importe_premiado": 0.0,
    "n_apues": 2153757880,
    "codigo_extracto": 55,
}


CUPON_GANADOR_EXAMPLE = {
    "fecha_sorteo": 20261021,
    "turno": "PV",
    "agencia": 97,
    "subagencia": 1,
    "maquina": 1,
    "maquina_real": 23382,
    "numero_cupon": 3640,
    "fecha_emision": 20261021,
    "hora_emision": "09:36:00",
    "numeros_apuesta": [
        2153771630
    ],
    "codigos_extractos": [
        50, 51, 52, 53, 54, 55, 56
    ],
    "cantidad_extractos": 7,
    "cantidad_lineas": 14,
    "cantidad_registros": 98,
    "importe_apostado": 980.0,
    "estado": "N",
    "anulado": False,
    "tiene_premio": True,
    "cantidad_premios": 1,
    "importe_premiado": 100.0,
    "n_apues": 2153771630,
    "codigo_extracto": None,
}


# Ejemplo ilustrativo de un cupón anulado.
# No corresponde a un cupón real verificado en Postman.

CUPON_ANULADO_EXAMPLE = {
    "fecha_sorteo": 20261021,
    "turno": "PV",
    "agencia": 100,
    "subagencia": 0,
    "maquina": 1,
    "maquina_real": 23000,
    "numero_cupon": 1234,
    "fecha_emision": 20261021,
    "hora_emision": "09:00:00",
    "numeros_apuesta": [
        2153000000
    ],
    "codigos_extractos": [
        50, 51, 52
    ],
    "cantidad_extractos": 3,
    "cantidad_lineas": 2,
    "cantidad_registros": 6,
    "importe_apostado": 600.0,
    "estado": "A",
    "anulado": True,
    "tiene_premio": False,
    "cantidad_premios": 0,
    "importe_premiado": 0.0,
    "n_apues": 2153000000,
    "codigo_extracto": None,
}


# ----------------------------------------------------------
# EJEMPLOS DE RESPUESTAS
# ----------------------------------------------------------

CUPONES_PAGINADOS_EXAMPLE = {
    "pagina": 1,
    "limite": 2,
    "sin_paginacion": False,
    "cantidad_cupones": 2,
    "hay_mas": True,
    "cupones": [
        CUPON_NORMAL_EXAMPLE,
        CUPON_UN_EXTRACTO_EXAMPLE,
    ],
}


CUPONES_SIN_PAGINACION_EXAMPLE = {
    "pagina": 1,
    "limite": None,
    "sin_paginacion": True,
    "cantidad_cupones": 1,
    "hay_mas": False,
    "cupones": [
        CUPON_NORMAL_EXAMPLE,
    ],
}


CUPONES_GANADORES_EXAMPLE = {
    "pagina": 1,
    "limite": 20,
    "sin_paginacion": False,
    "cantidad_cupones": 1,
    "hay_mas": False,
    "cupones": [
        CUPON_GANADOR_EXAMPLE,
    ],
}


CUPONES_ANULADOS_EXAMPLE = {
    "pagina": 1,
    "limite": 20,
    "sin_paginacion": False,
    "cantidad_cupones": 1,
    "hay_mas": False,
    "cupones": [
        CUPON_ANULADO_EXAMPLE,
    ],
}


CUPONES_SIN_RESULTADOS_EXAMPLE = {
    "pagina": 1,
    "limite": 20,
    "sin_paginacion": False,
    "cantidad_cupones": 0,
    "hay_mas": False,
    "cupones": [],
}


# ----------------------------------------------------------
# DESCRIPCIÓN DEL ENDPOINT
# ----------------------------------------------------------

CONSULTAR_CUPONES_DESCRIPTION = """
Permite consultar los cupones de Quiniela registrados
en el Sistema de Auditoría.

La consulta admite filtros por fecha, turno, agencia,
subagencia, máquina, número de cupón, extracto,
estado y existencia de premios.

Los resultados se devuelven agrupados por cupón,
evitando la duplicación cuando una misma apuesta
participa en múltiples extractos.

---

## 1. Modalidades de consulta

El endpoint admite dos modalidades de consulta.

| Parámetro | Con paginación | Sin paginación |
|-----------|----------------|----------------|
| sin_paginacion | false | true |
| pagina | Desde 1 | Debe ser 1 |
| limite | Entre 1 y 100 | No limita los resultados |
| Máximo por respuesta | 100 | 10.000 |
| Agencia o cupón obligatorio | No | Sí |

### 1.1. Consulta con paginación

Es la modalidad predeterminada del endpoint.

Si no se informa el parámetro `sin_paginacion`,
se utiliza automáticamente la paginación.

- `pagina`: número de página solicitado.
- `limite`: cantidad de cupones por página.
- Página predeterminada: 1.
- Límite predeterminado: 20.
- Límite máximo por página: 100.
- `hay_mas`: indica si existe una página siguiente.

**Ejemplo: primera página**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&pagina=1&limite=20
```

**Ejemplo: segunda página**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&pagina=2&limite=20
```

**Ejemplo: paginación explícita**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&sin_paginacion=false&pagina=1&limite=20
```

**Ejemplo: aumentar la cantidad por página**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&pagina=1&limite=50
```

### 1.2. Consulta sin paginación

Permite recuperar todos los cupones que coincidan
con los filtros solicitados, dentro del límite
de seguridad establecido.

Para utilizar esta modalidad:

- Informar `sin_paginacion=true`.
- Informar al menos `agencia` o `numero_cupon`.
- El parámetro `pagina` debe ser 1.
- El parámetro `limite` no limita los resultados,
  aunque conserva su validación de 1 a 100.
- El máximo permitido es de 10.000 cupones.
- Si se supera el máximo, se devuelve HTTP 422.
- No se devuelven resultados parciales por superar
  dicho máximo.

**Ejemplo: todos los cupones de una agencia**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&sin_paginacion=true
```

**Ejemplo: buscar un número de cupón en todas las agencias**

```http
GET /cupones?fecha_desde=20261021&numero_cupon=110&sin_paginacion=true
```

### 1.3. Ejemplo real de ambas modalidades

Consulta realizada para:

- Fecha: 21/10/2026.
- Turno: PV.
- Agencia: 97.

La consulta paginada devuelve:

```json
{
    "pagina": 1,
    "limite": 20,
    "sin_paginacion": false,
    "cantidad_cupones": 20,
    "hay_mas": true
}
```

La consulta sin paginación devuelve:

```json
{
    "pagina": 1,
    "limite": null,
    "sin_paginacion": true,
    "cantidad_cupones": 69,
    "hay_mas": false
}
```

Los ejemplos anteriores muestran únicamente los
metadatos de la respuesta. En ambos casos se incluye
también el arreglo `cupones`.

---

## 2. Filtros disponibles

| Parámetro | Tipo | Obligatorio | Descripción |
|-----------|------|-------------|-------------|
| fecha_desde | integer | Sí (*) | Fecha inicial AAAAMMDD |
| fecha_hasta | integer | No | Fecha final AAAAMMDD |
| fecha | integer | No | Parámetro anterior de compatibilidad |
| turno | string | No | Turno del sorteo |
| agencia | integer | No | Número de agencia |
| subagencia | integer | No | Número de subagencia |
| maquina | integer | No | Número de máquina |
| numero_cupon | integer | No | Número de cupón |
| codigo_extracto | integer | No | Código de extracto |
| solo_ganadores | boolean | No | Filtrar cupones premiados |
| anulados | boolean | No | Filtrar cupones anulados |
| pagina | integer | No | Número de página |
| limite | integer | No | Cantidad de cupones por página |
| sin_paginacion | boolean | No | Deshabilitar paginación |

(*) Puede utilizarse `fecha` en lugar de `fecha_desde`
por compatibilidad con integraciones anteriores.

Si se informan ambos parámetros, deben coincidir.

Los filtros informados se aplican de manera conjunta.

---

## 3. Fechas y turnos

Las fechas deben enviarse en formato numérico AAAAMMDD.

Ejemplo:

- 21/10/2026: `20261021`.

Si no se informa `fecha_hasta`, se consulta únicamente
la fecha inicial.

El rango máximo permitido es de siete días calendario
inclusive.

### Turnos disponibles

| Código | Descripción |
|--------|-------------|
| PV | La Previa |
| PR | Primera |
| M | Matutina |
| V | Vespertina |
| N | Nocturna |

Si no se informa el turno, la consulta incluye
todos los turnos que coincidan con los demás filtros.

**Ejemplo: consultar un rango de fechas**

```http
GET /cupones?fecha_desde=20261015&fecha_hasta=20261021&agencia=97
```

**Ejemplo: consultar todos los turnos de una fecha**

```http
GET /cupones?fecha_desde=20261021&agencia=97
```

---

## 4. Consulta por agencia, subagencia y máquina

**Consultar por agencia:**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97
```

**Consultar por agencia y subagencia:**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&subagencia=2
```

**Consultar por agencia, subagencia y máquina:**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&subagencia=2&maquina=1
```

El parámetro `maquina` corresponde al número de máquina
utilizado en la identificación del cupón.

El campo `maquina_real` se devuelve como información
adicional en la respuesta.

---

## 5. Consulta por número de cupón

El número de cupón por sí solo no necesariamente
identifica un cupón único.

Pueden existir cupones con el mismo número en distintas
agencias, subagencias, máquinas, fechas o turnos.

**Buscar por número de cupón:**

```http
GET /cupones?fecha_desde=20261021&numero_cupon=110
```

**Buscar un cupón específico:**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&subagencia=2&maquina=1&numero_cupon=110
```

**Buscar sin paginación:**

```http
GET /cupones?fecha_desde=20261021&numero_cupon=110&sin_paginacion=true
```

---

## 6. Consulta por extracto

Permite filtrar los registros correspondientes
a un determinado código de extracto.

**Ejemplo:**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&codigo_extracto=50
```

Cuando se utiliza este filtro, la agrupación y los
importes corresponden a los registros del extracto
seleccionado.

Para obtener la información agrupada de todos los
extractos del cupón, omitir `codigo_extracto`.

---

## 7. Cupones normales y anulados

### Cupones normales

Es el comportamiento predeterminado.

- `anulados=false`.
- Estado del cupón: `N`.
- Campo `anulado`: false.

**Ejemplo:**

```http
GET /cupones?fecha_desde=20261021&anulados=false
```

### Cupones anulados

Para consultar exclusivamente cupones anulados,
informar `anulados=true`.

- Estado del cupón: `A`.
- Campo `anulado`: true.
- No se consideran cupones ganadores.
- Los importes premiados se informan en cero.

**Ejemplo:**

```http
GET /cupones?fecha_desde=20261021&anulados=true
```

**Ejemplo: anulados por agencia**

```http
GET /cupones?fecha_desde=20261021&agencia=97&anulados=true
```

**Ejemplo: anulados sin paginación**

```http
GET /cupones?fecha_desde=20261021&agencia=97&anulados=true&sin_paginacion=true
```

Si no existen cupones anulados para los filtros
solicitados, se devuelve HTTP 200 con un listado vacío.

---

## 8. Cupones ganadores

Para consultar exclusivamente cupones premiados,
informar `solo_ganadores=true`.

**Ejemplo:**

```http
GET /cupones?fecha_desde=20261021&solo_ganadores=true
```

**Ejemplo: ganadores de una agencia**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&solo_ganadores=true
```

**Ejemplo: todos los ganadores de una agencia**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&solo_ganadores=true&sin_paginacion=true
```

Los campos relacionados con premios son:

- `tiene_premio`: indica si existen premios asociados.
- `cantidad_premios`: cantidad de registros de premios.
- `importe_premiado`: importe total premiado.

No se permite combinar:

- `anulados=true`.
- `solo_ganadores=true`.

Esta combinación devuelve HTTP 422.

---

## 9. Agrupación de cupones

Un cupón puede contener múltiples líneas de apuestas
y participar en distintos extractos.

La API agrupa los registros utilizando:

- Fecha de sorteo.
- Turno.
- Agencia.
- Subagencia.
- Máquina.
- Número de cupón.
- Estado.

De esta manera, un mismo cupón no se devuelve
repetido por cada extracto en el que participa.

### Ejemplo real: cupón 7405

- Agencia: 97.
- Subagencia: 0.
- Máquina: 2.
- Número de cupón: 7405.
- Número de apuesta: 2153757836.
- Cantidad de extractos: 7.
- Cantidad de líneas: 6.
- Cantidad de registros originales: 42.
- Importe apostado informado: $4.200.

La API devuelve un único objeto para este cupón,
en lugar de devolver 42 registros individuales.

Los extractos asociados se incluyen en:

```json
{
    "codigos_extractos": [
        50, 51, 52, 53, 54, 55, 56
    ],
    "cantidad_extractos": 7,
    "cantidad_lineas": 6,
    "cantidad_registros": 42,
    "importe_apostado": 4200.0
}
```

---

## 10. Estructura de la respuesta

### Metadatos generales

| Campo | Tipo | Descripción |
|-------|------|-------------|
| pagina | integer | Página consultada |
| limite | integer o null | Límite por página |
| sin_paginacion | boolean | Modalidad utilizada |
| cantidad_cupones | integer | Cantidad devuelta en la respuesta |
| hay_mas | boolean | Indica si existen más resultados |
| cupones | array | Listado de cupones agrupados |

`cantidad_cupones` representa la cantidad de cupones
devueltos en la respuesta actual.

No representa necesariamente el total de cupones
existentes cuando se utiliza paginación.

### Información individual de cada cupón

| Campo | Tipo | Descripción |
|-------|------|-------------|
| fecha_sorteo | integer | Fecha del sorteo AAAAMMDD |
| turno | string | Código del turno |
| agencia | integer | Número de agencia |
| subagencia | integer | Número de subagencia |
| maquina | integer | Número de máquina |
| maquina_real | integer | Identificador real de máquina |
| numero_cupon | integer | Número de cupón |
| fecha_emision | integer | Fecha de emisión AAAAMMDD |
| hora_emision | string | Hora de emisión HH:MM:SS |
| numeros_apuesta | array | Números de apuesta asociados |
| codigos_extractos | array | Códigos de extractos asociados |
| cantidad_extractos | integer | Cantidad de extractos distintos |
| cantidad_lineas | integer | Cantidad de líneas distintas |
| cantidad_registros | integer | Cantidad de registros agrupados |
| importe_apostado | number | Importe apostado agrupado |
| estado | string | Estado N o A |
| anulado | boolean | Indica si está anulado |
| tiene_premio | boolean | Indica si tiene premios |
| cantidad_premios | integer | Cantidad de registros premiados |
| importe_premiado | number | Importe premiado informado |
| n_apues | integer o null | Número de apuesta individual |
| codigo_extracto | integer o null | Código de extracto individual |

Los campos provenientes de datos opcionales de origen
pueden contener null.

### Campos de compatibilidad

Se mantienen los campos `n_apues` y `codigo_extracto`
para facilitar la compatibilidad con integraciones
anteriores.

- `n_apues`: contiene el número de apuesta cuando existe
  un único número asociado; en caso contrario, null.
- `codigo_extracto`: contiene el código cuando existe
  un único extracto asociado; en caso contrario, null.

Para nuevas integraciones se recomienda utilizar:

- `numeros_apuesta`.
- `codigos_extractos`.

### Cupón con un solo extracto

```json
{
    "codigos_extractos": [55],
    "cantidad_extractos": 1,
    "codigo_extracto": 55
}
```

### Cupón con múltiples extractos

```json
{
    "codigos_extractos": [50, 51, 52, 53, 54, 55, 56],
    "cantidad_extractos": 7,
    "codigo_extracto": null
}
```

---

## 11. Integración con frontend

### Para una tabla paginada

1. Consultar inicialmente `pagina=1`.
2. Informar la cantidad de elementos mediante `limite`.
3. Utilizar `hay_mas` para habilitar la página siguiente.
4. Incrementar `pagina` manteniendo los mismos filtros.
5. Reiniciar `pagina=1` cuando cambien los filtros.

La API no devuelve actualmente un contador global
de resultados ni la cantidad total de páginas.

### Para recuperar todos los resultados

1. Informar agencia o número de cupón.
2. Enviar `sin_paginacion=true`.
3. Mantener `pagina=1`.
4. Utilizar el arreglo `cupones` recibido.
5. Si se supera el límite de seguridad, utilizar
   paginación o aplicar filtros más específicos.

### Para identificar un cupón

No utilizar únicamente `numero_cupon` como
identificador único de una fila.

Utilizar la combinación de fecha, turno, agencia,
subagencia, máquina, número de cupón y estado.

### Para mostrar los extractos

Utilizar el arreglo `codigos_extractos`.

No utilizar exclusivamente `codigo_extracto`,
porque puede ser null cuando el cupón participa
en múltiples extractos.

---

## 12. Consultas sin resultados

Una consulta válida que no encuentra coincidencias
devuelve HTTP 200.

No se considera un error ni devuelve HTTP 404.

```json
{
    "pagina": 1,
    "limite": 20,
    "sin_paginacion": false,
    "cantidad_cupones": 0,
    "hay_mas": false,
    "cupones": []
}
```

---

## 13. Validaciones y restricciones

El endpoint devuelve HTTP 422 en los siguientes casos:

- No se informa fecha inicial.
- La fecha no tiene formato AAAAMMDD.
- La fecha informada no existe.
- La fecha final es anterior a la inicial.
- El rango supera siete días calendario.
- Los parámetros fecha y fecha_desde no coinciden.
- El turno informado no es válido.
- La página es inferior a 1.
- El límite está fuera del rango de 1 a 100.
- Se informan filtros numéricos negativos.
- Se solicitan anulados y ganadores simultáneamente.
- Se solicita una consulta sin paginación sin informar
  agencia ni número de cupón.
- Se solicita una página distinta de 1 sin paginación.
- Se supera el máximo de 10.000 cupones sin paginación.

### Ejemplo inválido: consulta masiva sin filtros

```http
GET /cupones?fecha_desde=20261021&sin_paginacion=true
```

### Ejemplo inválido: combinación de estados

```http
GET /cupones?fecha_desde=20261021&anulados=true&solo_ganadores=true
```

### Ejemplo inválido: página sin paginación

```http
GET /cupones?fecha_desde=20261021&agencia=97&sin_paginacion=true&pagina=2
```

---

## 14. Seguridad y autorización

El endpoint requiere autenticación mediante
un token de acceso JWT válido.

Enviar el encabezado:

```http
Authorization: Bearer <access_token>
```

Roles autorizados:

- ADMIN.
- OPERADOR.
- CONSULTA.

La operación es exclusivamente de lectura.

No modifica cupones, apuestas, resultados ni premios
registrados en la base de datos.
"""


# ----------------------------------------------------------
# CONFIGURACIÓN SWAGGER DEL ENDPOINT
# ----------------------------------------------------------

CONSULTAR_CUPONES_DOCS = {
    "summary": "Consultar cupones de Quiniela",
    "description": CONSULTAR_CUPONES_DESCRIPTION,
    "responses": {
        200: {
            "description": (
                "Consulta realizada correctamente. "
                "Devuelve cupones agrupados, con o sin "
                "paginación, según los filtros solicitados."
            ),
            "content": {
                "application/json": {
                    "examples": {
                        "consulta_paginada": {
                            "summary": (
                                "Consulta con paginación"
                            ),
                            "description": (
                                "Ejemplo de una página de "
                                "dos cupones, con más "
                                "resultados disponibles."
                            ),
                            "value": (
                                CUPONES_PAGINADOS_EXAMPLE
                            ),
                        },
                        "consulta_sin_paginacion": {
                            "summary": (
                                "Consulta sin paginación"
                            ),
                            "description": (
                                "Ejemplo de una búsqueda "
                                "específica que devuelve "
                                "todos sus resultados."
                            ),
                            "value": (
                                CUPONES_SIN_PAGINACION_EXAMPLE
                            ),
                        },
                        "cupones_ganadores": {
                            "summary": (
                                "Consulta de cupones ganadores"
                            ),
                            "description": (
                                "Ejemplo basado en un cupón "
                                "premiado devuelto por la API."
                            ),
                            "value": (
                                CUPONES_GANADORES_EXAMPLE
                            ),
                        },
                        "cupones_anulados": {
                            "summary": (
                                "Consulta de cupones anulados"
                            ),
                            "description": (
                                "Ejemplo ilustrativo de la "
                                "respuesta esperada para "
                                "cupones anulados."
                            ),
                            "value": (
                                CUPONES_ANULADOS_EXAMPLE
                            ),
                        },
                        "sin_resultados": {
                            "summary": (
                                "Consulta sin resultados"
                            ),
                            "description": (
                                "La consulta es válida, "
                                "pero no existen cupones "
                                "coincidentes."
                            ),
                            "value": (
                                CUPONES_SIN_RESULTADOS_EXAMPLE
                            ),
                        },
                    },
                },
            },
        },
        401: {
            "description": (
                "Usuario no autenticado, token inválido, "
                "token vencido o sesión revocada."
            ),
        },
        403: {
            "description": (
                "El usuario autenticado no posee "
                "los permisos necesarios."
            ),
        },
        422: {
            "description": (
                "Parámetros inválidos, rango de fechas "
                "incorrecto, combinación de filtros "
                "incompatible o límite de consulta excedido. "
                "El formato de respuesta depende del origen "
                "del error de validación."
            ),
            "content": {
                "application/json": {
                    "examples": {
                        "validacion_parametros": {
                            "summary": (
                                "Error de validación de parámetros"
                            ),
                            "description": (
                                "Validación automática de tipos, "
                                "valores y restricciones de "
                                "los parámetros de consulta."
                            ),
                            "value": {
                                "detail": [
                                    {
                                        "type": "greater_than_equal",
                                        "loc": [
                                            "query",
                                            "pagina",
                                        ],
                                        "msg": (
                                            "El valor es inferior "
                                            "al mínimo permitido."
                                        ),
                                    },
                                ],
                            },
                        },
                        "validacion_negocio": {
                            "summary": (
                                "Error de validación de negocio"
                            ),
                            "description": (
                                "Combinación incompatible de filtros, "
                                "rango de fechas inválido o límite "
                                "de consulta excedido."
                            ),
                            "value": {
                                "ok": False,
                                "error": {
                                    "code": "validation_error",
                                    "message": (
                                        "La solicitud contiene "
                                        "datos inválidos."
                                    ),
                                },
                            },
                        },
                    },
                },
            },
        },
        500: {
            "description": (
                "Error interno del servidor durante "
                "el procesamiento de la consulta."
            ),
        },
    },
}

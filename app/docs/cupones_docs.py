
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

Los cupones se ordenan por fecha y hora de emisión
en orden descendente, mostrando primero los más recientes.

Cuando coinciden la fecha y hora de emisión, se utilizan
los identificadores del cupón como criterios secundarios,
garantizando un orden determinista de los resultados.

Este ordenamiento se aplica tanto a las consultas
paginadas como a las consultas sin paginación.

---

## 1. Modalidades de consulta

El endpoint admite dos modalidades de consulta.

| Parámetro | Con paginación | Sin paginación |
|-----------|----------------|----------------|
| sin_paginacion | false | true |
| pagina | Desde 1 | Debe ser 1 |
| limite | Entre 1 y 100 | No limita los resultados |
| Máximo por respuesta | 100 | 10.000 |
| Agencia o cupón obligatorio | No | No |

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
- Informar `fecha_desde` o el parámetro compatible `fecha`.
- No es obligatorio informar agencia, subagencia,
  máquina, número de cupón, turno ni código de extracto.
- El parámetro `pagina` debe ser 1, que es su valor
  predeterminado.
- El parámetro `limite` no limita los resultados,
  aunque conserva su validación de 1 a 100.
- El máximo permitido es de 10.000 cupones.
- Si se supera el máximo, se devuelve HTTP 422.
- No se devuelven resultados parciales por superar
  dicho máximo.
- Los resultados se ordenan por fecha y hora de
  emisión descendente.

**Ejemplo: todos los cupones de una agencia**

```http
GET /cupones?fecha_desde=20261021&turno=PV&agencia=97&sin_paginacion=true
```

**Ejemplo: buscar un número de cupón en todas las agencias**

```http
GET /cupones?fecha_desde=20261021&numero_cupon=110&sin_paginacion=true
```

**Ejemplo: consulta sin filtros adicionales**

```http
GET /cupones?fecha_desde=20261021&sin_paginacion=true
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

# ==========================================================
# DOCUMENTACIÓN SWAGGER - DETALLE DE CUPÓN
# ==========================================================


# ----------------------------------------------------------
# EJEMPLO DE RESPUESTA
# ----------------------------------------------------------

# Ejemplo ilustrativo de un cupón con una jugada normal
# y una redoblona en un único extracto.

DETALLE_CUPON_EXAMPLE = {
    "fecha_sorteo": 20261021,
    "turno": "M",
    "agencia": 251,
    "subagencia": 4,
    "maquina": 2,
    "maquina_real": 23399,
    "numero_cupon": 6568,
    "n_apues": 2153791531,
    "numeros_apuesta": [
        2153791531
    ],
    "fecha_emision": 20261021,
    "hora_emision": "10:34:00",
    "estado": "N",
    "anulado": False,
    "codigos_extractos": [47],
    "cantidad_extractos": 1,
    "cantidad_lineas": 3,
    "cantidad_registros": 3,
    "cantidad_jugadas": 2,
    "importe_apostado": 200.0,
    "tiene_premio": True,
    "cantidad_premios": 2,
    "importe_premiado": 56000.0,
    "extractos": [
        {
            "codigo_extracto": 47,
            "codigo_loteria": 9,
            "nombre_extracto": "Córdoba",
            "provincia": "Córdoba",
            "cantidad_registros": 3,
            "cantidad_premios": 2,
            "importe_apostado": 200.0,
            "importe_premiado": 56000.0,
            "tiene_premio": True,
        },
    ],
    "jugadas": [
        {
            "tipo_jugada": "normal",
            "linea": 4,
            "linea_detalle": None,
            "numero_apostado": "72",
            "importe_apostado": 100.0,
            "importe_premiado": 7000.0,
            "cantidad_premios": 1,
            "cantidad_extractos": 1,
            "tiene_premio": True,
            "extractos": [
                {
                    "codigo_extracto": 47,
                    "codigo_loteria": 9,
                    "nombre_extracto": "Córdoba",
                    "provincia": "Córdoba",
                    "base": {
                        "registro_id": 101801205,
                        "linea": 4,
                        "numero": "72",
                        "cantidad_cifras": 2,
                        "alcance_desde": 0,
                        "alcance_hasta": 1,
                    },
                    "detalle": None,
                    "importe_apostado": 100.0,
                    "importe_premiado": 7000.0,
                    "tiene_premio": True,
                    "cantidad_premios": 1,
                    "premios": [
                        {
                            "premio_id": 899735,
                            "quiniela_exp_id": 101801205,
                            "quiniela_exp_id_redoblona": None,
                            "tipo_jugada": "normal",
                            "numero_apostado": "72",
                            "numero_resultado": "5072",
                            "orden_resultado": 1,
                            "cifras_acertadas": 2,
                            "multiplicador": 70,
                            "importe_apostado": 100.0,
                            "premio_base_redoblona": None,
                            "importe_premiado": 7000.0,
                        },
                    ],
                },
            ],
        },
        {
            "tipo_jugada": "redoblona",
            "linea": 5,
            "linea_detalle": 6,
            "numero_apostado": "72/58",
            "importe_apostado": 100.0,
            "importe_premiado": 49000.0,
            "cantidad_premios": 1,
            "cantidad_extractos": 1,
            "tiene_premio": True,
            "extractos": [
                {
                    "codigo_extracto": 47,
                    "codigo_loteria": 9,
                    "nombre_extracto": "Córdoba",
                    "provincia": "Córdoba",
                    "base": {
                        "registro_id": 101801206,
                        "linea": 5,
                        "numero": "72",
                        "cantidad_cifras": 2,
                        "alcance_desde": 0,
                        "alcance_hasta": 1,
                    },
                    "detalle": {
                        "registro_id": 101801207,
                        "linea": 6,
                        "numero": "58",
                        "cantidad_cifras": 2,
                        "alcance_desde": 0,
                        "alcance_hasta": 10,
                        "alcance_efectivo_desde": 2,
                        "alcance_efectivo_hasta": 11,
                    },
                    "importe_apostado": 100.0,
                    "importe_premiado": 49000.0,
                    "tiene_premio": True,
                    "cantidad_premios": 1,
                    "premios": [
                        {
                            "premio_id": 899736,
                            "quiniela_exp_id": 101801206,
                            "quiniela_exp_id_redoblona": 101801207,
                            "tipo_jugada": "redoblona",
                            "numero_apostado": "72/58",
                            "numero_resultado": "4858",
                            "orden_resultado": 2,
                            "cifras_acertadas": 2,
                            "multiplicador": 70,
                            "importe_apostado": 100.0,
                            "premio_base_redoblona": 7000.0,
                            "importe_premiado": 49000.0,
                        },
                    ],
                },
            ],
        },
    ],
}


# ----------------------------------------------------------
# DESCRIPCIÓN DEL ENDPOINT
# ----------------------------------------------------------

CONSULTAR_DETALLE_CUPON_DESCRIPTION = """
Permite consultar la información completa de un cupón
de Quiniela registrado en el Sistema de Auditoría.

Devuelve las líneas de apuestas, las jugadas agrupadas,
los extractos y los premios asociados al cupón.

La operación es exclusivamente de lectura.

No realiza un nuevo cálculo de premios ni modifica
la información almacenada en la base de datos.

---

## 1. Identificación del cupón

El número de cupón por sí solo no garantiza una
identificación única.

| Parámetro | Tipo | Obligatorio | Descripción |
|-----------|------|-------------|-------------|
| fecha_sorteo | integer | Sí | Fecha AAAAMMDD |
| turno | string | Sí | Turno del sorteo |
| agencia | integer | Sí | Número de agencia |
| subagencia | integer | Sí | Número de subagencia |
| maquina | integer | Sí | Número de máquina |
| numero_cupon | integer | Sí | Número de cupón |
| estado | string | Sí | Estado N o A |

Todos los parámetros son obligatorios.

Los valores de agencia, subagencia, máquina y número
de cupón deben ser mayores o iguales a cero.

El parámetro `maquina` no debe confundirse con
el campo informativo `maquina_real`.

---

## 2. Fechas, turnos y estados

La fecha debe enviarse en formato numérico AAAAMMDD
y corresponder a una fecha calendario válida.

### Turnos disponibles

| Código | Descripción |
|--------|-------------|
| PV | La Previa |
| PR | Primera |
| M | Matutina |
| V | Vespertina |
| N | Nocturna |

### Estados disponibles

| Código | Descripción |
|--------|-------------|
| N | Cupón normal |
| A | Cupón anulado |

Un cupón normal puede tener premios asociados
o no tener premios registrados.

---

## 3. Ejemplos de consulta

### 3.1. Cupón normal

    GET /cupones/detalle?fecha_sorteo=20261021&turno=PV&agencia=97&subagencia=2&maquina=1&numero_cupon=110&estado=N

Resultado verificado:

- Cantidad de extractos: 7.
- Cantidad de líneas: 3.
- Cantidad de registros: 21.
- Cantidad de jugadas: 3.
- Importe apostado: $2.100.
- Importe premiado: $0.

### 3.2. Cupón ganador

    GET /cupones/detalle?fecha_sorteo=20261021&turno=PV&agencia=97&subagencia=1&maquina=1&numero_cupon=3640&estado=N

Resultado verificado:

- Cantidad de extractos: 7.
- Cantidad de líneas: 14.
- Cantidad de registros: 98.
- Cantidad de jugadas: 14.
- Importe apostado: $980.
- Cantidad de premios: 1.
- Importe premiado: $100.

### 3.3. Cupón con redoblonas

    GET /cupones/detalle?fecha_sorteo=20261021&turno=M&agencia=251&subagencia=4&maquina=2&numero_cupon=6568&estado=N

Resultado verificado:

- Cantidad de extractos: 7.
- Cantidad de líneas: 8.
- Cantidad de registros: 56.
- Cantidad de jugadas: 6.
- Jugadas normales: 4.
- Redoblonas: 2.
- Importe apostado: $4.200.
- Cantidad de premios: 2.
- Importe premiado: $56.000.

### 3.4. Cupón anulado

    GET /cupones/detalle?fecha_sorteo=20261021&turno=M&agencia=298&subagencia=15&maquina=1&numero_cupon=4859&estado=A

Resultado verificado:

- Cantidad de extractos: 6.
- Cantidad de líneas: 3.
- Cantidad de registros: 18.
- Cantidad de jugadas: 3.
- Importe apostado registrado: $3.000.
- Cantidad de premios: 0.
- Importe premiado: $0.
- Estado: A.
- Anulado: true.

Los ejemplos corresponden a consultas realizadas
sobre los datos del entorno local de desarrollo.

---

## 4. Estructura general de la respuesta

La respuesta contiene un único objeto con tres
niveles principales de información:

1. Información general del cupón.
2. Resumen de los extractos asociados.
3. Detalle de las jugadas y sus premios.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| fecha_sorteo | integer | Fecha del sorteo |
| turno | string | Código del turno |
| agencia | integer | Número de agencia |
| subagencia | integer | Número de subagencia |
| maquina | integer | Número de máquina |
| maquina_real | integer o null | Identificador real de máquina |
| numero_cupon | integer | Número de cupón |
| n_apues | integer o null | Número de apuesta individual |
| numeros_apuesta | array | Números de apuesta asociados |
| fecha_emision | integer o null | Fecha de emisión |
| hora_emision | string o null | Hora de emisión |
| estado | string | Estado N o A |
| anulado | boolean | Indica si está anulado |
| codigos_extractos | array | Códigos de extractos asociados |
| cantidad_extractos | integer | Cantidad de extractos distintos |
| cantidad_lineas | integer | Cantidad de líneas distintas |
| cantidad_registros | integer | Cantidad de registros originales |
| cantidad_jugadas | integer | Cantidad de jugadas agrupadas |
| importe_apostado | number | Importe total apostado |
| tiene_premio | boolean | Existencia de premios asociados |
| cantidad_premios | integer | Cantidad de registros de premios |
| importe_premiado | number | Importe total premiado |
| extractos | array | Resumen por extracto |
| jugadas | array | Detalle de jugadas |

El campo `n_apues` contiene un valor cuando existe
un único número de apuesta asociado.

En caso contrario, se informa null y se utiliza
el arreglo `numeros_apuesta`.

---

## 5. Diferencia entre líneas, registros y jugadas

### Cantidad de líneas

Representa la cantidad de números de línea distintos
que componen el cupón.

### Cantidad de registros

Representa la cantidad de registros originales
asociados a los extractos del cupón.

### Cantidad de jugadas

Representa la cantidad de jugadas lógicas agrupadas.

Una jugada normal contiene una línea.

Una redoblona contiene una línea base y una línea
de detalle, pero se representa como una sola jugada.

Por este motivo, la cantidad de jugadas puede ser
inferior a la cantidad de líneas.

### Ejemplo del cupón 6568

| Concepto | Cantidad |
|----------|----------|
| Extractos | 7 |
| Líneas | 8 |
| Registros originales | 56 |
| Jugadas normales | 4 |
| Redoblonas | 2 |
| Jugadas totales | 6 |

---

## 6. Resumen de extractos

El arreglo `extractos` contiene los importes y
cantidades agrupados por extracto.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| codigo_extracto | integer | Código del extracto |
| codigo_loteria | integer | Código de lotería de origen |
| nombre_extracto | string o null | Nombre del extracto |
| provincia | string o null | Provincia asociada |
| cantidad_registros | integer | Registros del cupón en el extracto |
| cantidad_premios | integer | Premios registrados |
| importe_apostado | number | Importe apostado en el extracto |
| importe_premiado | number | Importe premiado en el extracto |
| tiene_premio | boolean | Existencia de premios |

Este arreglo permite construir un resumen por
lotería sin recorrer todas las jugadas.

No se deben agregar extractos que no estén presentes
en la respuesta.

Un cupón no necesariamente participa en las siete
loterías.

---

## 7. Detalle de jugadas

El arreglo `jugadas` contiene las jugadas agrupadas
del cupón.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| tipo_jugada | string | normal o redoblona |
| linea | integer | Número de línea base |
| linea_detalle | integer o null | Línea secundaria de redoblona |
| numero_apostado | string | Número o combinación apostada |
| importe_apostado | number | Importe total de la jugada |
| importe_premiado | number | Importe premiado de la jugada |
| cantidad_premios | integer | Premios asociados |
| cantidad_extractos | integer | Extractos distintos de la jugada |
| tiene_premio | boolean | Existencia de premios |
| extractos | array | Detalle de la jugada por extracto |

Los números apostados se devuelven como cadenas
de texto.

El frontend debe conservar este tipo de dato para
evitar perder ceros iniciales.

### 7.1. Jugada normal

- `tipo_jugada`: normal.
- `linea_detalle`: null.
- Contiene una línea base.
- El campo `detalle` de cada extracto es null.

### 7.2. Redoblona

- `tipo_jugada`: redoblona.
- `linea_detalle`: número de línea secundaria.
- Contiene una línea base y una línea de detalle.
- El número apostado se representa como base/detalle.

Ejemplo:

    {
        "tipo_jugada": "redoblona",
        "linea": 5,
        "linea_detalle": 6,
        "numero_apostado": "72/58"
    }

La identificación de redoblonas utiliza la lógica
de detección por patrón del sistema de cálculo.

La consulta no modifica los registros originales.

---

## 8. Información de cada jugada por extracto

Cada elemento de `jugadas[].extractos` contiene:

| Campo | Tipo | Descripción |
|-------|------|-------------|
| codigo_extracto | integer | Código del extracto |
| codigo_loteria | integer | Código de lotería |
| nombre_extracto | string o null | Nombre del extracto |
| provincia | string o null | Provincia asociada |
| base | object | Información de la línea base |
| detalle | object o null | Información de la línea secundaria |
| importe_apostado | number | Importe apostado en el extracto |
| importe_premiado | number | Importe premiado en el extracto |
| tiene_premio | boolean | Existencia de premios |
| cantidad_premios | integer | Cantidad de premios |
| premios | array | Registros de premios asociados |

### Información de la línea base

| Campo | Tipo | Descripción |
|-------|------|-------------|
| registro_id | integer | Identificador del registro original |
| linea | integer | Número de línea |
| numero | string | Número apostado |
| cantidad_cifras | integer | Cantidad de cifras apostadas |
| alcance_desde | integer | Posición inicial original |
| alcance_hasta | integer | Posición final original |

La línea secundaria de una redoblona contiene
los mismos campos y agrega:

| Campo | Tipo | Descripción |
|-------|------|-------------|
| alcance_efectivo_desde | integer | Posición inicial ajustada |
| alcance_efectivo_hasta | integer | Posición final ajustada |

---

## 9. Alcances de las redoblonas

La API conserva los alcances originales de las
líneas de apuestas.

También informa el alcance efectivo del detalle
de la redoblona, utilizando la misma regla aplicada
por el motor de cálculo.

Ejemplo:

    {
        "alcance_desde": 0,
        "alcance_hasta": 10,
        "alcance_efectivo_desde": 2,
        "alcance_efectivo_hasta": 11
    }

Este ajuste corresponde al caso en que la base
está apostada a la cabeza y el alcance original
del detalle es de 0 a 10.

El frontend no necesita recalcular los alcances
efectivos de las redoblonas.

---

## 10. Información de premios

Los premios se obtienen de los registros almacenados
por el sistema de cálculo.

Cada elemento de `premios` contiene:

| Campo | Tipo | Descripción |
|-------|------|-------------|
| premio_id | integer | Identificador del premio |
| quiniela_exp_id | integer | Identificador de la apuesta base |
| quiniela_exp_id_redoblona | integer o null | Identificador de la apuesta secundaria |
| tipo_jugada | string | Tipo de premio registrado |
| numero_apostado | string | Número o combinación apostada |
| numero_resultado | string | Número del resultado asociado |
| orden_resultado | integer | Posición del resultado |
| cifras_acertadas | integer | Cantidad de cifras acertadas |
| multiplicador | integer | Multiplicador registrado |
| importe_apostado | number | Importe apostado asociado al premio |
| premio_base_redoblona | number o null | Premio base de la redoblona |
| importe_premiado | number | Importe final del premio |

### Tipos de premios

- `normal`: premio por coincidencia.
- `aprox_3`: premio por aproximación de tres cifras.
- `aprox_4`: premio por aproximación de cuatro cifras.
- `redoblona`: premio correspondiente a una redoblona.

El tipo de premio no debe confundirse con el tipo
de jugada agrupada.

Una jugada normal puede contener premios normales
o premios por aproximación.

En las redoblonas, el importe premiado corresponde
al importe final almacenado por el motor de cálculo.

El número y la posición del resultado registrados
no representan necesariamente todas las combinaciones
ganadoras de una redoblona.

No se debe sumar `premio_base_redoblona` al campo
`importe_premiado`.

---

## 11. Importes monetarios

Los importes se devuelven expresados en pesos,
con conversión de las unidades monetarias de origen.

Se informan importes en los siguientes niveles:

- Total del cupón.
- Total por extracto.
- Total por jugada.
- Total de cada jugada por extracto.
- Importe individual de cada premio.

El frontend debe utilizar los importes informados
por la API.

No debe dividir nuevamente los valores por 100
ni recalcular los premios.

Los diferentes niveles representan agrupaciones
de la misma información y no deben sumarse entre sí.

Los importes se serializan con redondeo a dos
decimales, por lo que pueden existir diferencias
de redondeo entre agrupaciones.

---

## 12. Cupones anulados

Para consultar un cupón anulado se debe enviar
el parámetro `estado=A`.

La respuesta conserva las apuestas, las jugadas
y los extractos registrados originalmente.

Los importes apostados representan los importes
registrados, no necesariamente una recaudación válida.

Los campos relacionados con premios se informan
de la siguiente manera:

    {
        "estado": "A",
        "anulado": true,
        "tiene_premio": false,
        "cantidad_premios": 0,
        "importe_premiado": 0.0
    }

Los arreglos de premios de las jugadas se devuelven
vacíos.

---

## 13. Cupones sin premios

Cuando no existen premios positivos asociados,
se informa:

    {
        "tiene_premio": false,
        "cantidad_premios": 0,
        "importe_premiado": 0.0
    }

Esto indica que no existen premios positivos
registrados para el cupón al momento de la consulta.

No garantiza que el proceso de cálculo del sorteo
haya finalizado.

---

## 14. Integración con frontend

Para mostrar el detalle de un cupón seleccionado:

1. Obtener el objeto seleccionado del listado.
2. Recuperar sus siete campos de identificación.
3. Consultar GET /cupones/detalle.
4. Mostrar la información general del cupón.
5. Utilizar `extractos` para el resumen por lotería.
6. Utilizar `jugadas` para mostrar las apuestas.
7. Diferenciar jugadas normales y redoblonas.
8. Utilizar `premios` para mostrar los aciertos.
9. Identificar visualmente los cupones anulados.

### Consideraciones

- No utilizar únicamente el número de cupón.
- No agrupar nuevamente por extracto.
- No recalcular los importes.
- No asumir que todos los cupones tienen siete extractos.
- No asumir que cantidad_lineas y cantidad_jugadas
  representan el mismo concepto.

El endpoint devuelve el cupón completo, incluso
cuando el listado anterior fue filtrado por extracto.

No requiere paginación ni recibe un filtro por
código de extracto.

---

## 15. Cupón inexistente

A diferencia del endpoint de listado, una consulta
de detalle válida que no encuentra el cupón
devuelve HTTP 404.

Ejemplo:

    {
        "ok": false,
        "error": {
            "code": "not_found",
            "message": "El recurso solicitado no existe."
        }
    }

---

## 16. Validaciones

El endpoint devuelve HTTP 422 cuando:

- Falta un parámetro obligatorio.
- La fecha no tiene el formato requerido.
- La fecha calendario no existe.
- El turno no está permitido.
- El estado no está permitido.
- Se informa un identificador numérico negativo.
- El tipo de dato de un parámetro es incorrecto.

Los errores de validación automática contienen
un arreglo `detail`.

Los errores de validación de negocio contienen
los campos `ok` y `error`.

---

## 17. Seguridad y autorización

El endpoint requiere un token de acceso JWT válido.

Enviar el encabezado:

    Authorization: Bearer <access_token>

Roles autorizados:

- ADMIN.
- OPERADOR.
- CONSULTA.

La operación es exclusivamente de lectura.

No modifica cupones, apuestas, extractos,
resultados ni premios registrados.
"""


# ----------------------------------------------------------
# CONFIGURACIÓN SWAGGER DEL ENDPOINT
# ----------------------------------------------------------

CONSULTAR_DETALLE_CUPON_DOCS = {
    "summary": "Consultar detalle de un cupón",
    "description": CONSULTAR_DETALLE_CUPON_DESCRIPTION,
    "responses": {
        200: {
            "description": (
                "Detalle del cupón obtenido correctamente. "
                "Incluye información general, extractos, "
                "jugadas normales, redoblonas y premios."
            ),
            "content": {
                "application/json": {
                    "examples": {
                        "detalle_cupon": {
                            "summary": (
                                "Cupón con jugadas y premios"
                            ),
                            "description": (
                                "Ejemplo ilustrativo simplificado "
                                "de un cupón con una jugada normal "
                                "y una redoblona en un extracto. "
                                "No representa la respuesta completa "
                                "del cupón real 6568."
                            ),
                            "value": DETALLE_CUPON_EXAMPLE,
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
            "content": {
                "application/json": {
                    "examples": {
                        "sin_token": {
                            "summary": (
                                "Token de autenticación faltante"
                            ),
                            "value": {
                                "ok": False,
                                "error": {
                                    "code": (
                                        "authentication_required"
                                    ),
                                    "message": (
                                        "Se requiere un token "
                                        "de autenticación válido"
                                    ),
                                },
                            },
                        },
                        "token_invalido": {
                            "summary": (
                                "Token inválido o expirado"
                            ),
                            "value": {
                                "ok": False,
                                "error": {
                                    "code": "invalid_token",
                                    "message": (
                                        "Token inválido o expirado"
                                    ),
                                },
                            },
                        },
                    },
                },
            },
        },
        403: {
            "description": (
                "El usuario autenticado no posee "
                "los permisos necesarios."
            ),
        },
        404: {
            "description": (
                "No existe un cupón que coincida "
                "con los parámetros informados."
            ),
            "content": {
                "application/json": {
                    "example": {
                        "ok": False,
                        "error": {
                            "code": "not_found",
                            "message": (
                                "El recurso solicitado no existe."
                            ),
                        },
                    },
                },
            },
        },
        422: {
            "description": (
                "Parámetros inválidos o faltantes. "
                "El formato de respuesta depende "
                "del origen del error de validación."
            ),
            "content": {
                "application/json": {
                    "examples": {
                        "fecha_invalida": {
                            "summary": "Fecha inválida",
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
                        "turno_invalido": {
                            "summary": "Turno no permitido",
                            "value": {
                                "detail": [
                                    {
                                        "type": "literal_error",
                                        "loc": [
                                            "query",
                                            "turno",
                                        ],
                                        "msg": (
                                            "El valor ingresado "
                                            "no está permitido."
                                        ),
                                    },
                                ],
                            },
                        },
                        "estado_invalido": {
                            "summary": "Estado no permitido",
                            "value": {
                                "detail": [
                                    {
                                        "type": "literal_error",
                                        "loc": [
                                            "query",
                                            "estado",
                                        ],
                                        "msg": (
                                            "El valor ingresado "
                                            "no está permitido."
                                        ),
                                    },
                                ],
                            },
                        },
                        "agencia_negativa": {
                            "summary": "Agencia negativa",
                            "value": {
                                "detail": [
                                    {
                                        "type": (
                                            "greater_than_equal"
                                        ),
                                        "loc": [
                                            "query",
                                            "agencia",
                                        ],
                                        "msg": (
                                            "El valor es inferior "
                                            "al mínimo permitido."
                                        ),
                                    },
                                ],
                            },
                        },
                        "parametro_faltante": {
                            "summary": (
                                "Parámetro obligatorio faltante"
                            ),
                            "value": {
                                "detail": [
                                    {
                                        "type": "missing",
                                        "loc": [
                                            "query",
                                            "numero_cupon",
                                        ],
                                        "msg": "Campo obligatorio.",
                                    },
                                ],
                            },
                        },
                    },
                },
            },
        },
        500: {
            "description": (
                "Error interno del servidor durante "
                "la consulta del detalle del cupón."
            ),
        },
    },
}
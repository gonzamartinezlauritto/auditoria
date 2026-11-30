# =========================================================
# EJEMPLOS
# =========================================================

USUARIO_EJEMPLO = {
    "id": 2,
    "username": "operador1",
    "nombre": "Operador Prueba",
    "email": "operador1@ejemplo.com",
    "rol": "operador",
    "activo": True,
}


# =========================================================
# RESPUESTAS COMUNES
# =========================================================

RESPUESTA_401 = {
    "description": (
        "No autenticado. Token ausente, inválido, "
        "expirado o sesión revocada."
    ),
}

RESPUESTA_403 = {
    "description": (
        "Acceso denegado. El usuario no posee "
        "los permisos necesarios o se encuentra inactivo."
    ),
}

RESPUESTA_404 = {
    "description": "Usuario no encontrado.",
}

RESPUESTA_422 = {
    "description": (
        "Error de validación de los datos enviados."
    ),
}

RESPUESTA_500 = {
    "description": "Error interno del servidor.",
}

RESPUESTA_409_DUPLICADO = {
    "description": (
        "El username o email indicado "
        "ya pertenece a otro usuario."
    ),
}

RESPUESTA_409_ULTIMO_ADMIN = {
    "description": (
        "La operación dejaría al sistema "
        "sin administradores activos."
    ),
    "content": {
        "application/json": {
            "example": {
                "ok": False,
                "error": {
                    "code": "last_active_admin",
                    "message": (
                        "No se puede eliminar, desactivar "
                        "o cambiar el rol del último "
                        "administrador activo."
                    ),
                },
            },
        },
    },
}

RESPUESTA_409_ACTUALIZACION = {
    "description": (
        "El username o email ya pertenece a otro usuario, "
        "o la operación dejaría al sistema "
        "sin administradores activos."
    ),
}


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================

def respuesta_exitosa(
    descripcion: str,
    ejemplo: dict | list,
) -> dict:

    return {
        "description": descripcion,
        "content": {
            "application/json": {
                "example": ejemplo,
            },
        },
    }


# =========================================================
# PERFIL AUTENTICADO
# =========================================================

ME_DOCS = {
    "summary": "Consultar perfil autenticado",
    "description": (
        "Devuelve la información pública del usuario "
        "asociado al token JWT enviado en la solicitud.\n\n"
        "Requiere una sesión válida y un usuario activo."
    ),
    "responses": {
        200: respuesta_exitosa(
            "Perfil obtenido correctamente.",
            USUARIO_EJEMPLO,
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        500: RESPUESTA_500,
    },
}


# =========================================================
# CREAR USUARIO
# =========================================================

CREAR_USUARIO_DOCS = {
    "summary": "Crear usuario",
    "description": (
        "Crea un nuevo usuario en el sistema.\n\n"
        "**Rol requerido:** ADMIN.\n\n"
        "**Roles permitidos:** admin, operador y consulta.\n\n"
        "Validaciones:\n"
        "- Username entre 3 y 100 caracteres.\n"
        "- Nombre entre 2 y 150 caracteres.\n"
        "- Email válido de hasta 150 caracteres.\n"
        "- Contraseña entre 8 y 128 caracteres.\n"
        "- No se permiten campos adicionales.\n\n"
        "El username y el email deben ser únicos.\n\n"
        "La contraseña se almacena mediante un hash "
        "y nunca se incluye en la respuesta."
    ),
    "responses": {
        201: respuesta_exitosa(
            "Usuario creado correctamente.",
            USUARIO_EJEMPLO,
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        409: RESPUESTA_409_DUPLICADO,
        422: RESPUESTA_422,
        500: RESPUESTA_500,
    },
}


# =========================================================
# LISTAR USUARIOS
# =========================================================

LISTAR_USUARIOS_DOCS = {
    "summary": "Listar usuarios",
    "description": (
        "Obtiene el listado de usuarios registrados "
        "en el sistema.\n\n"
        "**Rol requerido:** ADMIN.\n\n"
        "No incluye contraseñas, hashes ni tokens."
    ),
    "responses": {
        200: respuesta_exitosa(
            "Usuarios obtenidos correctamente.",
            [
                {
                    "id": 1,
                    "username": "admin",
                    "nombre": "Administrador",
                    "email": "admin@ejemplo.com",
                    "rol": "admin",
                    "activo": True,
                },
                USUARIO_EJEMPLO,
            ],
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        500: RESPUESTA_500,
    },
}


# =========================================================
# OBTENER USUARIO POR ID
# =========================================================

OBTENER_USUARIO_DOCS = {
    "summary": "Consultar usuario por ID",
    "description": (
        "Obtiene un usuario específico mediante "
        "su identificador.\n\n"
        "**Rol requerido:** ADMIN."
    ),
    "responses": {
        200: respuesta_exitosa(
            "Usuario encontrado.",
            USUARIO_EJEMPLO,
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        404: RESPUESTA_404,
        422: RESPUESTA_422,
        500: RESPUESTA_500,
    },
}


# =========================================================
# ACTUALIZACIÓN COMPLETA
# =========================================================

ACTUALIZAR_USUARIO_DOCS = {
    "summary": "Actualizar usuario",
    "description": (
        "Actualiza username, nombre, email y rol "
        "de un usuario existente.\n\n"
        "**Rol requerido:** ADMIN.\n\n"
        "Deben enviarse todos los campos requeridos.\n\n"
        "**Roles permitidos:** admin, operador y consulta.\n\n"
        "No se permiten campos adicionales.\n\n"
        "Si se modifica el rol del usuario, "
        "se revocan todas sus sesiones.\n\n"
        "No se permite modificar el rol "
        "del último administrador activo."
    ),
    "responses": {
        200: respuesta_exitosa(
            "Usuario actualizado correctamente.",
            {
                **USUARIO_EJEMPLO,
                "username": "operador_actualizado",
                "nombre": "Operador Actualizado",
                "email": "actualizado@ejemplo.com",
            },
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        404: RESPUESTA_404,
        409: RESPUESTA_409_ACTUALIZACION,
        422: RESPUESTA_422,
        500: RESPUESTA_500,
    },
}


# =========================================================
# ACTUALIZACIÓN PARCIAL
# =========================================================

EDITAR_USUARIO_PARCIAL_DOCS = {
    "summary": "Editar usuario parcialmente",
    "description": (
        "Permite modificar uno o más datos "
        "de un usuario existente.\n\n"
        "**Rol requerido:** ADMIN.\n\n"
        "Campos disponibles:\n"
        "- username\n"
        "- nombre\n"
        "- email\n"
        "- rol\n\n"
        "Los campos omitidos conservan su valor actual.\n\n"
        "Debe enviarse al menos un campo válido.\n\n"
        "No se permiten valores nulos ni campos adicionales.\n\n"
        "**Roles permitidos:** admin, operador y consulta.\n\n"
        "Si se modifica el rol, se revocan "
        "todas las sesiones del usuario.\n\n"
        "No se permite modificar el rol "
        "del último administrador activo."
    ),
    "responses": {
        200: respuesta_exitosa(
            "Usuario actualizado correctamente.",
            {
                **USUARIO_EJEMPLO,
                "nombre": "Operador Editado",
            },
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        404: RESPUESTA_404,
        409: RESPUESTA_409_ACTUALIZACION,
        422: RESPUESTA_422,
        500: RESPUESTA_500,
    },
}


# =========================================================
# CAMBIAR ESTADO
# =========================================================

CAMBIAR_ESTADO_DOCS = {
    "summary": "Cambiar estado de usuario",
    "description": (
        "Activa o desactiva un usuario del sistema.\n\n"
        "**Rol requerido:** ADMIN.\n\n"
        "- true: usuario activo.\n"
        "- false: usuario inactivo.\n\n"
        "El campo activo debe ser un booleano JSON.\n\n"
        "Al desactivar un usuario se revocan "
        "todas sus sesiones.\n\n"
        "Un usuario inactivo no puede iniciar sesión.\n\n"
        "La reactivación no recupera sesiones revocadas.\n\n"
        "No se permite desactivar "
        "al último administrador activo."
    ),
    "responses": {
        200: respuesta_exitosa(
            "Estado actualizado correctamente.",
            {
                **USUARIO_EJEMPLO,
                "activo": False,
            },
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        404: RESPUESTA_404,
        409: RESPUESTA_409_ULTIMO_ADMIN,
        422: RESPUESTA_422,
        500: RESPUESTA_500,
    },
}


# =========================================================
# ELIMINAR USUARIO
# =========================================================

ELIMINAR_USUARIO_DOCS = {
    "summary": "Eliminar usuario",
    "description": (
        "Elimina definitivamente el usuario indicado "
        "del sistema.\n\n"
        "**Rol requerido:** ADMIN.\n\n"
        "Las sesiones asociadas al usuario "
        "se eliminan mediante ON DELETE CASCADE.\n\n"
        "La operación es irreversible.\n\n"
        "No se permite eliminar "
        "al último administrador activo.\n\n"
        "Si se desea conservar el registro del usuario, "
        "se recomienda utilizar la desactivación."
    ),
    "responses": {
        200: respuesta_exitosa(
            "Usuario eliminado correctamente.",
            {
                "message": (
                    "Usuario eliminado correctamente"
                ),
            },
        ),
        401: RESPUESTA_401,
        403: RESPUESTA_403,
        404: RESPUESTA_404,
        409: RESPUESTA_409_ULTIMO_ADMIN,
        422: RESPUESTA_422,
        500: RESPUESTA_500,
    },
}
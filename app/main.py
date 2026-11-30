
import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)

from app.config import CORS_ORIGINS

from app.core.logger import logger

from app.services.rate_limit_service import (
    limpiar_limites_expirados,
)

from app.docs.openapi_docs import (
    API_DESCRIPTION,
    OPENAPI_TAGS,
)

from app.exceptions.base import AppException

from app.exceptions.handlers import (
    app_exception_handler,
    request_validation_exception_handler,
    http_exception_handler,
    unhandled_exception_handler,
)

from app.routers.auditoria_router import router as auditoria_router
from app.routers.auth_router import router as auth_router
from app.routers.calculo_router import router as calculo_router
from app.routers.comparacion_router import router as comparacion_router
from app.routers.cupones_router import router as cupones_router
from app.routers.dbf_router import router as dbf_router
from app.routers.exp_router import router as exp_router
from app.routers.extractos_router import router as extractos_router
from app.routers.proceso_router import router as proceso_router
from app.routers.reporte_router import router as reporte_router
from app.routers.users_router import router as users_router

from app.services.bootstrap_service import crear_admin_inicial


# ==========================================
# CICLO DE VIDA DE LA APLICACIÓN
# ==========================================

async def _limpieza_rate_limits() -> None:

    while True:

        try:

            eliminados = await asyncio.to_thread(
                limpiar_limites_expirados
            )

            if eliminados:

                logger.info(
                    "Rate limits expirados eliminados: %s",
                    eliminados,
                )

        except Exception as error:

            logger.error(
                "Error limpiando rate limits: tipo=%s",
                type(error).__name__,
            )

        await asyncio.sleep(900)


@asynccontextmanager
async def lifespan(app: FastAPI):

    await asyncio.to_thread(crear_admin_inicial)

    tarea_limpieza = asyncio.create_task(
        _limpieza_rate_limits(),
        name="auth_rate_limits_cleanup",
    )

    try:

        yield

    finally:

        tarea_limpieza.cancel()

        with suppress(asyncio.CancelledError):

            await tarea_limpieza


# ==========================================
# CONFIGURACIÓN DE FASTAPI
# ==========================================

app = FastAPI(
    title="Auditoría Quiniela API",
    description=API_DESCRIPTION,
    version="1.0.0",
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
    debug=False,
)


# ==========================================
# MANEJADORES GLOBALES DE EXCEPCIONES
# ==========================================

app.add_exception_handler(
    AppException,
    app_exception_handler,
)

app.add_exception_handler(
    RequestValidationError,
    request_validation_exception_handler,
)

app.add_exception_handler(
    StarletteHTTPException,
    http_exception_handler,
)

app.add_exception_handler(
    Exception,
    unhandled_exception_handler,
)


# ==========================================
# REGISTRO DE ROUTERS
# ==========================================

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(exp_router)
app.include_router(extractos_router)
app.include_router(calculo_router)
app.include_router(dbf_router)
app.include_router(comparacion_router)
app.include_router(auditoria_router)
app.include_router(reporte_router)
app.include_router(proceso_router)
app.include_router(cupones_router)


# ==========================================
# INFORMACIÓN DE LA API
# ==========================================

@app.get(
    "/",
    tags=["Sistema"],
    summary="Información de la API",
)
def root():

    return {
        "message": "API Auditoría Quiniela funcionando",
        "version": "1.0.0",
    }


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get(
    "/health",
    tags=["Sistema"],
    summary="Verificar estado de la API",
)
def health_check():

    return {
        "ok": True,
        "status": "healthy",
    }


# ==========================================
# CONFIGURACIÓN GLOBAL CORS
# ==========================================

# CORS envuelve toda la aplicación ASGI.
# Esto permite incluir los headers CORS
# incluso en respuestas de errores inesperados.

application = CORSMiddleware(
    app=app,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
     expose_headers=["Retry-After"],
)

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

from app.config import DB_CONFIG


config = context.config


if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# El proyecto utiliza consultas SQL directamente,
# sin modelos ORM de SQLAlchemy.
target_metadata = None


def get_database_url() -> URL:
    """
    Construye la URL de conexión utilizando
    la configuración existente del proyecto.

    URL.create permite manejar correctamente
    contraseñas con caracteres especiales.
    """
    return URL.create(
        drivername="postgresql+psycopg2",
        username=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        database=DB_CONFIG["dbname"],
        query={
            "sslmode": DB_CONFIG["sslmode"],
        },
    )


def run_migrations_offline() -> None:
    """
    Genera las sentencias SQL de las migraciones
    sin establecer una conexión con PostgreSQL.
    """
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={
            "paramstyle": "named",
        },
        version_table_schema="public",
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Ejecuta las migraciones estableciendo
    una conexión con PostgreSQL.
    """
    connectable = create_engine(
        get_database_url(),
        poolclass=pool.NullPool,
    )

    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                version_table_schema="public",
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
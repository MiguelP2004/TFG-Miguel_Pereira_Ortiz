# MÓDULO DE CONEXIÓN Y CONFIGURACIÓN DE PERSISTENCIA (PostgreSQL + SQLAlchemy)

# database.py - Configuración de persistencia y sesiones ACID
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Url de conexión a PostgreSQL: postgresql://usuario:contraseña@servidor:puerto/nombre_base_de_datos
SQLALCHEMY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:password@localhost:5432/hotel_tfg_db"
)

# echo=True permite auditar en consola las sentencias SQL reales y bloqueos FOR UPDATE
engine = create_engine(SQLALCHEMY_DATABASE_URL, echo=True)

# autocommit=False y autoflush=False garantizan la Atomicidad y Consistencia (ACID)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Todas las clases deben heredar de esta clase para que SQLAlchemy pueda mapearlas a tablas en la base de datos
Base = declarative_base()

# Aquí llevamos a cabo la inyección de dependencias para obtener una sesión de base de datos en cada petición HTTP
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
# MODELO ENTIDAD-RELACIÓN (E/R) 
# Estructura el inventario de habitaciones, clientes, reservas y facturación

from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from database import Base

# Estos son los enumerados que definen los posibles estados de las habitaciones y reservas, 
# garantizando la consistencia de datos (Propiedad 'C' de ACID) en la base de datos PostgreSQL
class TipoHabitacion(str, enum.Enum):
    INDIVIDUAL = "INDIVIDUAL"
    DOBLE = "DOBLE"
    SUITE = "SUITE"

class EstadoHabitacion(str, enum.Enum):
    DISPONIBLE = "DISPONIBLE"
    MANTENIMIENTO = "MANTENIMIENTO"

class EstadoReserva(str, enum.Enum):
    CONFIRMADA = "CONFIRMADA"
    CANCELADA = "CANCELADA"
    COMPLETADA = "COMPLETADA"

# models.py - Definición de entidades relacionales y restricciones en PostgreSQL
class Huesped(Base):
    __tablename__ = "huespedes"
    id_huesped = Column(Integer, primary_key=True, index=True)
    dni_pasaporte = Column(String(20), unique=True, index=True, nullable=False)
    nombre = Column(String(100), nullable=False)
    apellidos = Column(String(150), nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    telefono = Column(String(30), nullable=True)
    fecha_registro = Column(DateTime, default=datetime.utcnow)
    reservas = relationship("Reserva", back_populates="huesped")

class Habitacion(Base):
    __tablename__ = "habitaciones"
    id_habitacion = Column(Integer, primary_key=True, index=True)
    numero = Column(String(10), unique=True, nullable=False)
    tipo = Column(Enum(TipoHabitacion), nullable=False)
    precio_noche = Column(Float, nullable=False)
    estado_operativo = Column(Enum(EstadoHabitacion), default=EstadoHabitacion.DISPONIBLE, nullable=False)
    reservas = relationship("Reserva", back_populates="habitacion")

class Reserva(Base):
    __tablename__ = "reservas"
    id_reserva = Column(Integer, primary_key=True, index=True)
    id_huesped = Column(Integer, ForeignKey("huespedes.id_huesped"), nullable=False)
    id_habitacion = Column(Integer, ForeignKey("habitaciones.id_habitacion"), nullable=False)
    fecha_entrada = Column(Date, nullable=False, index=True)
    fecha_salida = Column(Date, nullable=False, index=True)
    estado = Column(Enum(EstadoReserva), default=EstadoReserva.CONFIRMADA, nullable=False)
    precio_total = Column(Float, nullable=False)
    fecha_creacion = Column(DateTime, default=datetime.utcnow)
    huesped = relationship("Huesped", back_populates="reservas")
    habitacion = relationship("Habitacion", back_populates="reservas")
    factura = relationship("Factura", back_populates="reserva", uselist=False)

class Factura(Base):
    __tablename__ = "facturas"
    id_factura = Column(Integer, primary_key=True, index=True)
    id_reserva = Column(Integer, ForeignKey("reservas.id_reserva"), unique=True, nullable=False)
    numero_factura = Column(String(50), unique=True, nullable=False)
    fecha_emision = Column(DateTime, default=datetime.utcnow)
    base_imponible = Column(Float, nullable=False)
    iva_porcentaje = Column(Float, default=10.0, nullable=False)
    importe_total = Column(Float, nullable=False)
    pagada = Column(Integer, default=1)
    reserva = relationship("Reserva", back_populates="factura")
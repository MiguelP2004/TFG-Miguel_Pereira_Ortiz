# schemas.py
# ESQUEMAS DE VALIDACIÓN DE DATOS (Pydantic DTOs)

from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import Optional
from datetime import date, datetime
from models import TipoHabitacion, EstadoHabitacion, EstadoReserva

# ESQUEMAS DE HABITACIÓN (INVENTARIO)
class HabitacionBase(BaseModel):
    numero: str = Field(...,min_length=1,max_length=10,
    description="Número o identificador único de la habitación (ej. '101', '204B')",examples=["101"])
    tipo: TipoHabitacion = Field(...,
    description="Categoría de la habitación (INDIVIDUAL, DOBLE, SUITE)")
    precio_noche: float = Field(...,gt=0,
    description="Tarifa por noche en euros (debe ser estrictamente mayor que 0)",examples=[85.50])
    estado_operativo: EstadoHabitacion = Field(default=EstadoHabitacion.DISPONIBLE,
    description="Estado físico de la habitación en el inventario del hotel")

class HabitacionCreate(HabitacionBase):
    pass

class HabitacionUpdate(BaseModel):
    numero: Optional[str] = Field(None, min_length=1, max_length=10)
    tipo: Optional[TipoHabitacion] = None
    precio_noche: Optional[float] = Field(None, gt=0)
    estado_operativo: Optional[EstadoHabitacion] = None

class HabitacionResponse(HabitacionBase):
    id_habitacion: int
    model_config = ConfigDict(from_attributes=True)

# ESQUEMAS DE HUÉSPED (PERFILES DE CLIENTES)
class HuespedBase(BaseModel):
    dni_pasaporte: str = Field(...,min_length=3,max_length=20,
    description="Documento de identidad o pasaporte único del cliente",examples=["12345678A"])
    nombre: str = Field(...,min_length=1,max_length=100,
    description="Nombre del huésped",examples=["Carlos"])
    apellidos: str = Field(...,min_length=1,max_length=150,
    description="Apellidos del huésped",examples=["García Pérez"])
    email: str = Field(...,max_length=120,pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$",
    description="Correo electrónico único del huésped",examples=["carlos.garcia@email.com"])
    telefono: Optional[str] = Field(default=None,max_length=30,
    description="Teléfono de contacto del huésped (opcional)",examples=["+34 600123456"])

class HuespedCreate(HuespedBase):
    pass

class HuespedUpdate(BaseModel):
    dni_pasaporte: Optional[str] = Field(None, min_length=3, max_length=20)
    nombre: Optional[str] = Field(None, min_length=1, max_length=100)
    apellidos: Optional[str] = Field(None, min_length=1, max_length=150)
    email: Optional[str] = Field(None, max_length=120, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    telefono: Optional[str] = Field(None, max_length=30)

class HuespedResponse(HuespedBase):
    id_huesped: int
    fecha_registro: datetime

    model_config = ConfigDict(from_attributes=True)

# ESQUEMAS DE FACTURA (MÓDULO DE FACTURACIÓN AUTOMATIZADA)
class FacturaResponse(BaseModel):
    id_factura: int 
    id_reserva: int
    numero_factura: str
    fecha_emision: datetime
    base_imponible: float
    iva_porcentaje: float
    importe_total: float
    pagada: int
    model_config = ConfigDict(from_attributes=True)

# ESQUEMAS DE RESERVA (NÚCLEO TRANSACCIONAL Y ANTI-OVERBOOKING)
class ReservaCreate(BaseModel):
    id_huesped: int = Field(...,gt=0,
    description="ID del huésped que realiza la reserva",examples=[1])
    id_habitacion: int = Field(...,gt=0,
    description="ID de la habitación que se desea reservar",examples=[1])
    fecha_entrada: date = Field(...,
    description="Fecha de Check-in (formato YYYY-MM-DD)",examples=["2026-11-10"])
    fecha_salida: date = Field(...,
    description="Fecha de Check-out (formato YYYY-MM-DD)",examples=["2026-11-15"])

    @model_validator(mode="after")
    def validar_rango_fechas(self):
        """ Garantiza la Consistencia (ACID) validando que la fecha de salida
        sea estrictamente posterior a la fecha de entrada (mínimo 1 noche)."""
        if self.fecha_salida <= self.fecha_entrada:
            raise ValueError(
                "La fecha de salida (check-out) debe "
                "ser estrictamente posterior a la fecha de entrada (check-in)."
            )
        return self

class ReservaResponse(BaseModel):
    id_reserva: int
    id_huesped: int
    id_habitacion: int
    fecha_entrada: date
    fecha_salida: date
    estado: EstadoReserva
    precio_total: float
    fecha_creacion: datetime
    # Incluye automáticamente los datos de la factura 
    # generada en la misma transacción atómica
    factura: Optional[FacturaResponse] = None
    model_config = ConfigDict(from_attributes=True)

# ESQUEMA DE MÉTRICAS DE OCUPACIÓN Y RENDIMIENTO
class MetricasOcupacionResponse(BaseModel):
    fecha_referencia: date
    total_habitaciones: int
    habitaciones_operativas: int
    habitaciones_mantenimiento: int
    habitaciones_ocupadas: int
    habitaciones_libres: int
    tasa_ocupacion_porcentaje: float
    reservas_confirmadas_totales: int
    reservas_canceladas_totales: int
    ingresos_totales_facturados: float
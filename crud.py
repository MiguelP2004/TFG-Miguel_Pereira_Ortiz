# crud.py
# CAPA DE ACCESO A DATOS, OPERACIONES CRUD Y CONTROL DE CONCURRENCIA (SQLAlchemy)

from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from typing import Optional
from datetime import date, datetime
import models
import schemas

# OPERACIONES CRUD DE HABITACIONES (INVENTARIO)
def obtener_habitacion_por_id(db: Session, id_habitacion: int):
    """Busca una habitación por su clave primaria (id_habitacion)."""
    return db.query(models.Habitacion).filter(
        models.Habitacion.id_habitacion == id_habitacion).first()

def obtener_habitacion_por_numero(db: Session, numero: str):
    """
    Busca una habitación por su número identificativo (ej. '101').
    Vital para verificar que no se dupliquen números de habitación antes de insertar.
    """
    return db.query(models.Habitacion).filter(
        models.Habitacion.numero == numero).first()

def obtener_habitaciones(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    tipo: Optional[models.TipoHabitacion] = None,
    estado: Optional[models.EstadoHabitacion] = None):
    """
    Devuelve el listado del inventario de habitaciones del hotel.
    Permite filtrar opcionalmente por categoría (tipo) y estado operativo.
    """
    query = db.query(models.Habitacion)

    if tipo is not None:
        query = query.filter(models.Habitacion.tipo == tipo)
    if estado is not None:
        query = query.filter(models.Habitacion.estado_operativo == estado)

    return query.order_by(models.Habitacion.numero).offset(skip).limit(limit).all()

def crear_habitacion(db: Session, habitacion: schemas.HabitacionCreate):
    """Registra una nueva habitación en PostgreSQL dentro de una transacción segura."""
    nueva_habitacion = models.Habitacion(
        numero=habitacion.numero, tipo=habitacion.tipo,
        precio_noche=habitacion.precio_noche, estado_operativo=habitacion.estado_operativo)
    db.add(nueva_habitacion)
    db.commit()
    db.refresh(nueva_habitacion)
    return nueva_habitacion

def actualizar_habitacion(
    db: Session,
    habitacion_db: models.Habitacion,
    datos_actualizados: schemas.HabitacionUpdate):
    """Actualiza parcialmente los campos enviados de una habitación."""
    datos_dict = datos_actualizados.model_dump(exclude_unset=True)
    for campo, valor in datos_dict.items():
        setattr(habitacion_db, campo, valor)
    db.commit()
    db.refresh(habitacion_db)
    return habitacion_db


def eliminar_habitacion(db: Session, habitacion_db: models.Habitacion):
    """Elimina físicamente una habitación del inventario."""
    db.delete(habitacion_db)
    db.commit()

# OPERACIONES CRUD DE HUÉSPEDES (CLIENTES)
def obtener_huesped_por_id(db: Session, id_huesped: int):
    """Busca un huésped por su clave primaria (id_huesped)."""
    return db.query(models.Huesped).filter(
        models.Huesped.id_huesped == id_huesped
    ).first()


def obtener_huesped_por_dni(db: Session, dni_pasaporte: str):
    """Busca un huésped por su DNI o Pasaporte."""
    return db.query(models.Huesped).filter(
        models.Huesped.dni_pasaporte == dni_pasaporte
    ).first()


def obtener_huesped_por_email(db: Session, email: str):
    """Busca un huésped por su correo electrónico."""
    return db.query(models.Huesped).filter(
        models.Huesped.email == email
    ).first()


def obtener_huespedes(db: Session, skip: int = 0, limit: int = 100):
    """Devuelve el listado paginado de todos los huéspedes ordenados alfabéticamente."""
    return db.query(models.Huesped).order_by(
        models.Huesped.apellidos, models.Huesped.nombre
    ).offset(skip).limit(limit).all()


def crear_huesped(db: Session, huesped: schemas.HuespedCreate):
    """Registra un nuevo huésped en PostgreSQL."""
    nuevo_huesped = models.Huesped(
        dni_pasaporte=huesped.dni_pasaporte,
        nombre=huesped.nombre,
        apellidos=huesped.apellidos,
        email=huesped.email,
        telefono=huesped.telefono
    )
    db.add(nuevo_huesped)
    db.commit()
    db.refresh(nuevo_huesped)
    return nuevo_huesped


def actualizar_huesped(
    db: Session,
    huesped_db: models.Huesped,
    datos_actualizados: schemas.HuespedUpdate
):
    """Actualiza parcialmente los datos personales o de contacto de un huésped."""
    datos_dict = datos_actualizados.model_dump(exclude_unset=True)

    for campo, valor in datos_dict.items():
        setattr(huesped_db, campo, valor)

    db.commit()
    db.refresh(huesped_db)
    return huesped_db


def eliminar_huesped(db: Session, huesped_db: models.Huesped):
    """Elimina el registro de un huésped de la base de datos."""
    db.delete(huesped_db)
    db.commit()

# MOTOR TRANSACCIONAL DE RESERVAS Y FACTURACIÓN (ANTI-OVERBOOKING)
def crear_reserva_con_bloqueo_pesimista(
    db: Session, reserva_in: schemas.ReservaCreate
):
    """Ejecuta la creación de una reserva y su factura 1:1 como una transacción
    atómica indivisible, aplicando bloqueo pesimista de fila anti-overbooking."""
    try:
        # 1. Validamos la existencia del huésped
        huesped = db.query(models.Huesped).filter(
            models.Huesped.id_huesped == reserva_in.id_huesped
        ).first()
        if not huesped:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    "No existe ningún huésped registrado "
                    f"con ID {reserva_in.id_huesped}."
                )
            )
 
        # 2. Adquisición del bloqueo pesimista exclusivo (SELECT ... FOR UPDATE)
        habitacion_bloqueada = (
            db.query(models.Habitacion)
            .filter(models.Habitacion.id_habitacion == reserva_in.id_habitacion)
            .with_for_update().first()
        )
        if not habitacion_bloqueada:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No existe la habitación con ID {reserva_in.id_habitacion}."
            )
 
        # 3. Verificamos que la habitación esté operativamente DISPONIBLE
        if (
            habitacion_bloqueada.estado_operativo
            != models.EstadoHabitacion.DISPONIBLE
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"La habitación '{habitacion_bloqueada.numero}' no se puede "
                    "reservar porque se encuentra en estado "
                    f"'{habitacion_bloqueada.estado_operativo.value}'."
                )
            )
 
        # 4. Comprobamos colisión de fechas bajo cerrojo activo
        reserva_solapada = (
            db.query(models.Reserva)
            .filter(
                models.Reserva.id_habitacion == reserva_in.id_habitacion,
                models.Reserva.estado == models.EstadoReserva.CONFIRMADA,
                models.Reserva.fecha_entrada < reserva_in.fecha_salida,
                models.Reserva.fecha_salida > reserva_in.fecha_entrada
            ).first()
        )
        if reserva_solapada:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Overbooking prevenido: La habitación "
                    f"'{habitacion_bloqueada.numero}' ya está reservada "
                    f"entre el {reserva_solapada.fecha_entrada} "
                    f"y el {reserva_solapada.fecha_salida}."
                )
            )
 
        # 5. Cálculo automatizado de estancia y facturación (10 % IVA hotelero)
        numero_noches = (reserva_in.fecha_salida - reserva_in.fecha_entrada).days
        iva_porcentaje = 10.0
        base_imponible = round(numero_noches * habitacion_bloqueada.precio_noche, 2)
        importe_total = round(base_imponible * (1.0 + (iva_porcentaje / 100.0)), 2)
 
        # 6. Instanciación de la Reserva y sincronización intermedia (flush)
        nueva_reserva = models.Reserva(
            id_huesped=reserva_in.id_huesped,
            id_habitacion=reserva_in.id_habitacion,
            fecha_entrada=reserva_in.fecha_entrada,
            fecha_salida=reserva_in.fecha_salida,
            estado=models.EstadoReserva.CONFIRMADA,
            precio_total=importe_total
        )
        db.add(nueva_reserva)
        db.flush()  # Obtiene 'id_reserva' sin hacer COMMIT ni soltar el lock
 
        # 7. Generación automática de la Factura vinculada (Relación 1:1)
        codigo_factura = f"FAC-{datetime.utcnow().year}-{nueva_reserva.id_reserva:05d}"
        nueva_factura = models.Factura(
            id_reserva=nueva_reserva.id_reserva,
            numero_factura=codigo_factura,
            base_imponible=base_imponible,
            iva_porcentaje=iva_porcentaje,
            importe_total=importe_total,
            pagada=1
        )
        db.add(nueva_factura)
 
        # 8. Confirmación atómica y liberación de FOR UPDATE
        db.commit()
        db.refresh(nueva_reserva)
        return nueva_reserva
 
    except HTTPException:
        db.rollback()  # Libera inmediatamente el cerrojo ante error 404/409
        raise
    except Exception as error_interno:
        db.rollback()  # Cumplimiento estricto de Atomicidad (propiedad A de ACID)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Fallo transaccional crítico. Se ha ejecutado ROLLBACK "
                f"automático: {str(error_interno)}"
            )
        )

def obtener_reservas(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    estado: Optional[models.EstadoReserva] = None
):
    """Lista todas las reservas del hotel, permitiendo filtrar por su estado."""
    query = db.query(models.Reserva)
    if estado is not None:
        query = query.filter(models.Reserva.estado == estado)
    return query.order_by(models.Reserva.fecha_entrada.desc()).offset(skip).limit(limit).all()


def obtener_reserva_por_id(db: Session, id_reserva: int):
    """Obtiene una reserva específica junto con su factura asociada."""
    return db.query(models.Reserva).filter(
        models.Reserva.id_reserva == id_reserva
    ).first()


def obtener_reservas_por_huesped(db: Session, id_huesped: int):
    """Recupera el histórico completo de reservas y transacciones de un cliente."""
    return (
        db.query(models.Reserva)
        .filter(models.Reserva.id_huesped == id_huesped)
        .order_by(models.Reserva.fecha_creacion.desc())
        .all()
    )


def cancelar_reserva(db: Session, reserva_db: models.Reserva):
    """ Cancela una reserva de forma atómica, liberando la disponibilidad de la habitación
    para esas fechas y actualizando el estado de su factura asociada. """
    reserva_db.estado = models.EstadoReserva.CANCELADA
    if reserva_db.factura:
        reserva_db.factura.pagada = 0  # Marca la factura como anulada/reembolsada
    db.commit()
    db.refresh(reserva_db)
    return reserva_db

def buscar_habitaciones_disponibles(db: Session, fecha_entrada: date, fecha_salida: date,
 tipo: Optional[models.TipoHabitacion] = None):
    """
    Consulta qué habitaciones en estado DISPONIBLE no tienen ninguna reserva
    CONFIRMADA que se solape con el rango de fechas solicitado.
    """
    # Subconsulta con los IDs de habitaciones ocupadas en ese rango temporal
    subquery_ocupadas = (
        db.query(models.Reserva.id_habitacion)
        .filter(
            models.Reserva.estado == models.EstadoReserva.CONFIRMADA,
            models.Reserva.fecha_entrada < fecha_salida,
            models.Reserva.fecha_salida > fecha_entrada
        )
    )

    query = db.query(models.Habitacion).filter(
        models.Habitacion.estado_operativo == models.EstadoHabitacion.DISPONIBLE,
        ~models.Habitacion.id_habitacion.in_(subquery_ocupadas)
    )

    if tipo is not None:
        query = query.filter(models.Habitacion.tipo == tipo)

    return query.order_by(models.Habitacion.numero).all()

# CONSULTA DE FACTURACIÓN
def obtener_facturas(db: Session, skip: int = 0, limit: int = 100):
    """Devuelve el listado de todas las facturas emitidas por el hotel."""
    return db.query(models.Factura).order_by(
        models.Factura.fecha_emision.desc()
    ).offset(skip).limit(limit).all()


def obtener_factura_por_id(db: Session, id_factura: int):
    """Busca una factura específica por su clave primaria."""
    return db.query(models.Factura).filter(
        models.Factura.id_factura == id_factura
    ).first()

# ANÁLISIS DE MÉTRICAS DE OCUPACIÓN Y FACTURACIÓN (KPIs DEL HOTEL)
def obtener_metricas_ocupacion(db: Session, fecha_referencia: date):
    """ Calcula las métricas operativas de ocupación e ingresos del hotel
    para una fecha determinada (por defecto la fecha actual). """
    total_habitaciones = db.query(models.Habitacion).count()
    habitaciones_operativas = db.query(models.Habitacion).filter(
        models.Habitacion.estado_operativo == models.EstadoHabitacion.DISPONIBLE
    ).count()
    habitaciones_mantenimiento = db.query(models.Habitacion).filter(
        models.Habitacion.estado_operativo == models.EstadoHabitacion.MANTENIMIENTO
    ).count()
    # Habitaciones ocupadas en la fecha de referencia (Entrada <= Fecha < Salida)
    # Solo cuentan las DISPONIBLES, el mismo conjunto que se usa como divisor
    habitaciones_ocupadas = (
        db.query(models.Reserva.id_habitacion)
        .join(
            models.Habitacion,
            models.Habitacion.id_habitacion == models.Reserva.id_habitacion
        )
        .filter(
            models.Habitacion.estado_operativo == models.EstadoHabitacion.DISPONIBLE,
            models.Reserva.estado == models.EstadoReserva.CONFIRMADA,
            models.Reserva.fecha_entrada <= fecha_referencia,
            models.Reserva.fecha_salida > fecha_referencia
        ).distinct().count())
    habitaciones_libres = max(0, habitaciones_operativas - habitaciones_ocupadas)
    tasa_ocupacion = (
        round((habitaciones_ocupadas / habitaciones_operativas) * 100.0, 2)
        if habitaciones_operativas > 0 else 0.0)
    reservas_confirmadas = db.query(models.Reserva).filter(
        models.Reserva.estado == models.EstadoReserva.CONFIRMADA).count()
    reservas_canceladas = db.query(models.Reserva).filter(
        models.Reserva.estado == models.EstadoReserva.CANCELADA).count()
    # Suma de importe_total de todas las facturas activas (pagada = 1)
    facturas_pagadas = db.query(models.Factura).filter(models.Factura.pagada == 1).all()
    ingresos_totales = round(sum(f.importe_total for f in facturas_pagadas), 2)
    return schemas.MetricasOcupacionResponse(
        fecha_referencia=fecha_referencia, total_habitaciones=total_habitaciones, 
        habitaciones_operativas=habitaciones_operativas, habitaciones_mantenimiento=habitaciones_mantenimiento, 
        habitaciones_ocupadas=habitaciones_ocupadas, habitaciones_libres=habitaciones_libres, 
        tasa_ocupacion_porcentaje=tasa_ocupacion, reservas_confirmadas_totales=reservas_confirmadas, 
        reservas_canceladas_totales=reservas_canceladas, ingresos_totales_facturados=ingresos_totales)
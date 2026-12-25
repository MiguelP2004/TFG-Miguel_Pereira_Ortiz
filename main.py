# main.py
from fastapi import FastAPI, Depends, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date
import os

from database import engine, Base, get_db
import models
import schemas
import crud

# Inicialización de la aplicación FastAPI con metadatos académicos del TFG
app = FastAPI(
    title="API de Gestión Hotelera y Control de Concurrencia - TFG - Miguel Pereira Ortiz",
    description=("Backend RESTful diseñado para prevenir condiciones de carrera (overbooking) "
        "mediante bloqueos transaccionales pesimistas en PostgreSQL."),
    version="1.0.0")

# Configuración de CORS para permitir la comunicación con el Frontend de validación (PoC)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],)

# Creación de tablas en PostgreSQL
Base.metadata.create_all(bind=engine)

# ENDPOINTS DE MONITORIZACIÓN, MÉTRICAS Y FRONTEND (PoC)

@app.get("/", tags=["Estado del Sistema y Métricas"])
async def verificar_estado():
    """
    Endpoint inicial de prueba (Healthcheck) para verificar que la API RESTful
    está operativa y respondiendo peticiones asíncronas.
    """
    return {
        "estado": "Online",
        "proyecto": "TFG - Sistema de Gestión Hotelera",
        "autor": "Miguel Pereira Ortiz",
        "motor_concurrencia": "PostgreSQL MVCC + FastAPI ASGI",
        "frontend_poc_url": "http://127.0.0.1:8000/app"
    }
@app.get(
    "/metricas/",
    response_model=schemas.MetricasOcupacionResponse,
    tags=["Estado del Sistema y Métricas"],
    summary="Obtener métricas de ocupación y facturación del hotel"
)
def consultar_metricas_ocupacion(
    fecha_referencia: date = Query(default_factory=date.today, description="Fecha para calcular la ocupación (YYYY-MM-DD)"),
    db: Session = Depends(get_db)
):
    """
    Calcula en tiempo real el porcentaje de ocupación del hotel, disponibilidad de inventario
    e ingresos facturados acumulados (Objetivo específico 5 de la memoria del TFG).
    """
    return crud.obtener_metricas_ocupacion(db=db, fecha_referencia=fecha_referencia)
@app.get("/app", include_in_schema=False)
async def servir_frontend_poc():
    """Sirve la interfaz web de validación (Proof of Concept) en http://127.0.0.1:8000/app."""
    ruta_html = os.path.join(os.path.dirname(__file__), "index.html")
    if not os.path.exists(ruta_html):
        raise HTTPException(status_code=404, detail="No se encontró el archivo index.html")
    return FileResponse(ruta_html, headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

# ENDPOINTS DE GESTIÓN DE INVENTARIO (HABITACIONES - CRUD Y DISPONIBILIDAD)
@app.post("/habitaciones/", response_model=schemas.HabitacionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Inventario - Habitaciones"],
    summary="Registrar una nueva habitación en el hotel")
def crear_nueva_habitacion(
    habitacion: schemas.HabitacionCreate,
    db: Session = Depends(get_db)):
    habitacion_existente = crud.obtener_habitacion_por_numero(db, numero=habitacion.numero)
    if habitacion_existente:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ya existe una habitación registrada con el número '{habitacion.numero}'.")
    return crud.crear_habitacion(db=db, habitacion=habitacion)

@app.get("/habitaciones/disponibles/", response_model=List[schemas.HabitacionResponse],
    tags=["Inventario - Habitaciones"],
    summary="Consultar habitaciones disponibles en un rango de fechas")
def consultar_disponibilidad(
    fecha_entrada: date = Query(..., 
    description="Fecha de Check-in (YYYY-MM-DD)", examples=["2026-11-10"]),
    fecha_salida: date = Query(...,
    description="Fecha de Check-out (YYYY-MM-DD)", examples=["2026-11-15"]),
    tipo: Optional[models.TipoHabitacion] = Query(None,
    description="Filtrar por categoría de habitación"),
    db: Session = Depends(get_db)):
    if fecha_salida <= fecha_entrada:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
            detail="La fecha de salida debe ser estrictamente posterior a la fecha de entrada.")
    return crud.buscar_habitaciones_disponibles(
        db=db, fecha_entrada=fecha_entrada, fecha_salida=fecha_salida, tipo=tipo)
        
@app.get(
    "/habitaciones/",
    response_model=List[schemas.HabitacionResponse],
    tags=["Inventario - Habitaciones"],
    summary="Listar el inventario de habitaciones")
def listar_habitaciones(
    skip: int = 0,
    limit: int = 100,
    tipo: Optional[models.TipoHabitacion] = None,
    estado: Optional[models.EstadoHabitacion] = None,
    db: Session = Depends(get_db)):
    return crud.obtener_habitaciones(db=db, skip=skip, limit=limit, tipo=tipo, estado=estado)


@app.get(
    "/habitaciones/{id_habitacion}",
    response_model=schemas.HabitacionResponse,
    tags=["Inventario - Habitaciones"],
    summary="Obtener detalle de una habitación por su ID"
)
def obtener_habitacion(id_habitacion: int, db: Session = Depends(get_db)):
    habitacion = crud.obtener_habitacion_por_id(db, id_habitacion=id_habitacion)
    if not habitacion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la habitación con ID {id_habitacion}."
        )
    return habitacion


@app.patch(
    "/habitaciones/{id_habitacion}",
    response_model=schemas.HabitacionResponse,
    tags=["Inventario - Habitaciones"],
    summary="Modificar precio, tipo o estado operativo de una habitación"
)
def actualizar_datos_habitacion(
    id_habitacion: int,
    datos_actualizados: schemas.HabitacionUpdate,
    db: Session = Depends(get_db)
):
    habitacion_db = crud.obtener_habitacion_por_id(db, id_habitacion=id_habitacion)
    if not habitacion_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la habitación con ID {id_habitacion}."
        )

    if datos_actualizados.numero and datos_actualizados.numero != habitacion_db.numero:
        colision = crud.obtener_habitacion_por_numero(db, numero=datos_actualizados.numero)
        if colision:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El número de habitación '{datos_actualizados.numero}' ya está en uso."
            )

    return crud.actualizar_habitacion(
        db=db,
        habitacion_db=habitacion_db,
        datos_actualizados=datos_actualizados
    )


@app.delete(
    "/habitaciones/{id_habitacion}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Inventario - Habitaciones"],
    summary="Eliminar una habitación del inventario"
)
def borrar_habitacion(id_habitacion: int, db: Session = Depends(get_db)):
    habitacion_db = crud.obtener_habitacion_por_id(db, id_habitacion=id_habitacion)
    if not habitacion_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la habitación con ID {id_habitacion}."
        )
    if habitacion_db.reservas:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"No se puede eliminar la habitación '{habitacion_db.numero}' "
                f"porque tiene reservas asociadas. Cambie su estado a MANTENIMIENTO."
            )
        )
    crud.eliminar_habitacion(db=db, habitacion_db=habitacion_db)
    return None

# ENDPOINTS DE GESTIÓN DE CLIENTES (HUÉSPEDES - CRUD E HISTORIAL)

@app.post(
    "/huespedes/",
    response_model=schemas.HuespedResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Clientes - Huéspedes"],
    summary="Registrar un nuevo huésped en el sistema"
)
def crear_nuevo_huesped(
    huesped: schemas.HuespedCreate,
    db: Session = Depends(get_db)
):
    if crud.obtener_huesped_por_dni(db, dni_pasaporte=huesped.dni_pasaporte):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ya existe un huésped registrado con el DNI/Pasaporte '{huesped.dni_pasaporte}'."
        )

    if crud.obtener_huesped_por_email(db, email=huesped.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El correo electrónico '{huesped.email}' ya está asociado a otro huésped."
        )

    return crud.crear_huesped(db=db, huesped=huesped)


@app.get(
    "/huespedes/",
    response_model=List[schemas.HuespedResponse],
    tags=["Clientes - Huéspedes"],
    summary="Listar todos los huéspedes registrados"
)
def listar_huespedes(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    return crud.obtener_huespedes(db=db, skip=skip, limit=limit)


@app.get(
    "/huespedes/{id_huesped}",
    response_model=schemas.HuespedResponse,
    tags=["Clientes - Huéspedes"],
    summary="Obtener perfil de un huésped por su ID interno"
)
def obtener_huesped(id_huesped: int, db: Session = Depends(get_db)):
    huesped = crud.obtener_huesped_por_id(db, id_huesped=id_huesped)
    if not huesped:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el huésped con ID {id_huesped}."
        )
    return huesped


@app.get(
    "/huespedes/dni/{dni_pasaporte}",
    response_model=schemas.HuespedResponse,
    tags=["Clientes - Huéspedes"],
    summary="Buscar un huésped por su DNI o Pasaporte"
)
def buscar_huesped_por_documento(dni_pasaporte: str, db: Session = Depends(get_db)):
    huesped = crud.obtener_huesped_por_dni(db, dni_pasaporte=dni_pasaporte)
    if not huesped:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe ningún huésped con el documento '{dni_pasaporte}'."
        )
    return huesped


@app.get(
    "/huespedes/{id_huesped}/historial",
    response_model=List[schemas.ReservaResponse],
    tags=["Clientes - Huéspedes"],
    summary="Consultar el histórico de reservas y facturas de un huésped"
)
def obtener_historial_huesped(id_huesped: int, db: Session = Depends(get_db)):
    huesped = crud.obtener_huesped_por_id(db, id_huesped=id_huesped)
    if not huesped:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el huésped con ID {id_huesped}."
        )
    return crud.obtener_reservas_por_huesped(db=db, id_huesped=id_huesped)


@app.patch(
    "/huespedes/{id_huesped}",
    response_model=schemas.HuespedResponse,
    tags=["Clientes - Huéspedes"],
    summary="Actualizar datos de contacto o personales de un huésped"
)
def actualizar_datos_huesped(
    id_huesped: int,
    datos_actualizados: schemas.HuespedUpdate,
    db: Session = Depends(get_db)
):
    huesped_db = crud.obtener_huesped_por_id(db, id_huesped=id_huesped)
    if not huesped_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el huésped con ID {id_huesped}."
        )

    if datos_actualizados.dni_pasaporte and datos_actualizados.dni_pasaporte != huesped_db.dni_pasaporte:
        if crud.obtener_huesped_por_dni(db, dni_pasaporte=datos_actualizados.dni_pasaporte):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El DNI/Pasaporte '{datos_actualizados.dni_pasaporte}' ya pertenece a otro huésped."
            )

    if datos_actualizados.email and datos_actualizados.email != huesped_db.email:
        if crud.obtener_huesped_por_email(db, email=datos_actualizados.email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El email '{datos_actualizados.email}' ya pertenece a otro huésped."
            )

    return crud.actualizar_huesped(
        db=db,
        huesped_db=huesped_db,
        datos_actualizados=datos_actualizados
    )


@app.delete(
    "/huespedes/{id_huesped}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Clientes - Huéspedes"],
    summary="Eliminar un huésped del sistema"
)
def borrar_huesped(id_huesped: int, db: Session = Depends(get_db)):
    huesped_db = crud.obtener_huesped_por_id(db, id_huesped=id_huesped)
    if not huesped_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró el huésped con ID {id_huesped}."
        )
    if huesped_db.reservas:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"No se puede eliminar el huésped con ID {id_huesped} "
                f"porque tiene reservas registradas en el historial."
            )
        )
    crud.eliminar_huesped(db=db, huesped_db=huesped_db)
    return None

# ENDPOINTS DE RESERVAS Y CONTROL DE CONCURRENCIA (BLOQUEO PESIMISTA)

@app.post(
    "/reservas/",
    response_model=schemas.ReservaResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Reservas y Concurrencia (Anti-Overbooking)"],
    summary="Crear una reserva atómica con bloqueo pesimista (SELECT ... FOR UPDATE)"
)
def crear_reserva(
    reserva: schemas.ReservaCreate,
    db: Session = Depends(get_db)
):
    return crud.crear_reserva_con_bloqueo_pesimista(db=db, reserva_in=reserva)


@app.get(
    "/reservas/",
    response_model=List[schemas.ReservaResponse],
    tags=["Reservas y Concurrencia (Anti-Overbooking)"],
    summary="Listar todas las reservas del hotel"
)
def listar_reservas(
    skip: int = 0,
    limit: int = 100,
    estado: Optional[models.EstadoReserva] = None,
    db: Session = Depends(get_db)
):
    return crud.obtener_reservas(db=db, skip=skip, limit=limit, estado=estado)


@app.get(
    "/reservas/{id_reserva}",
    response_model=schemas.ReservaResponse,
    tags=["Reservas y Concurrencia (Anti-Overbooking)"],
    summary="Obtener detalle de una reserva y su factura por ID"
)
def obtener_detalle_reserva(id_reserva: int, db: Session = Depends(get_db)):
    reserva = crud.obtener_reserva_por_id(db=db, id_reserva=id_reserva)
    if not reserva:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la reserva con ID {id_reserva}."
        )
    return reserva


@app.patch(
    "/reservas/{id_reserva}/cancelar",
    response_model=schemas.ReservaResponse,
    tags=["Reservas y Concurrencia (Anti-Overbooking)"],
    summary="Cancelar una reserva activa y liberar la habitación"
)
def cancelar_reserva_existente(id_reserva: int, db: Session = Depends(get_db)):
    reserva_db = crud.obtener_reserva_por_id(db=db, id_reserva=id_reserva)
    if not reserva_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la reserva con ID {id_reserva}."
        )

    if reserva_db.estado == models.EstadoReserva.CANCELADA:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Esta reserva ya se encuentra cancelada."
        )

    return crud.cancelar_reserva(db=db, reserva_db=reserva_db)

# ENDPOINTS DE FACTURACIÓN

@app.get(
    "/facturas/",
    response_model=List[schemas.FacturaResponse],
    tags=["Facturación"],
    summary="Listar todas las facturas emitidas"
)
def listar_facturas(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.obtener_facturas(db=db, skip=skip, limit=limit)


@app.get(
    "/facturas/{id_factura}",
    response_model=schemas.FacturaResponse,
    tags=["Facturación"],
    summary="Obtener detalle de una factura por su ID"
)
def obtener_detalle_factura(id_factura: int, db: Session = Depends(get_db)):
    factura = crud.obtener_factura_por_id(db=db, id_factura=id_factura)
    if not factura:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontró la factura con ID {id_factura}."
        )
    return factura
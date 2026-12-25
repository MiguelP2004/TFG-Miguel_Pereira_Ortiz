# Sistema de Gestión de Reservas y Operaciones para un Hotel (TFG)

**Enfoque en arquitectura *backend* y control de concurrencia transaccional anti-*overbooking***

* **Autor:** Miguel Pereira Ortiz
* **Tutor:** Jose Antonio Calvo-Manzano Villalón
* **Titulación:** Grado en Ingeniería Informática — ETSI Informáticos (Universidad Politécnica de Madrid)
* **Departamento:** Lenguajes y Sistemas Informáticos e Ingeniería de Software

---

## Descripción general

Plataforma *backend* orientada a servicios (SOA/RESTful) diseñada para centralizar la lógica de negocio de un establecimiento hotelero y erradicar el *overbooking* accidental causado por condiciones de carrera (*race conditions*).

El núcleo del sistema combina el motor multiversión (**MVCC**) de **PostgreSQL 18** con **bloqueos pesimistas a nivel de fila (`SELECT ... FOR UPDATE`)** y sesiones transaccionales estrictas **ACID** (`autocommit=False`, `autoflush=False`), garantizando que la verificación de solapamiento de intervalos semiabiertos `[fecha_entrada, fecha_salida)`, la creación de la reserva y la emisión de su factura 1:1 con IVA del 10 % se ejecuten como una única operación atómica indivisible.

---

## Arquitectura y estructura del proyecto

| Fichero | Capa | Responsabilidad |
| :--- | :--- | :--- |
| `database.py` | Persistencia y sesiones | Conexión a PostgreSQL (`DATABASE_URL`), motor SQLAlchemy (`echo=True`) y fábrica `SessionLocal` ACID. |
| `models.py` | Modelo relacional (ORM) | Enumerados nativos y tablas normalizadas en 3FN (`huespedes`, `habitaciones`, `reservas`, `facturas`). |
| `schemas.py` | Validación DTO (Pydantic v2) | Contratos de entrada/salida, `Field(gt=0, pattern=...)` y validador algorítmico de fechas. |
| `crud.py` | Lógica de negocio y ACID | Operaciones CRUD, subconsulta de disponibilidad, bloqueo `SELECT ... FOR UPDATE`, cancelación y KPIs. |
| `main.py` | API RESTful (FastAPI/ASGI) | Middleware CORS, inicialización de tablas y 22 endpoints HTTP (21 OpenAPI 3.1 + `GET /app`). |
| `index.html` | Cliente PoC (SPA) | Panel de validación en tiempo real y simulador de estrés concurrente con `Promise.all()`. |
| `requirements.txt` | Dependencias | Versiones fijadas de las 16 dependencias del entorno virtual Python. |

---

## Stack tecnológico

* **Lenguaje y servidor:** Python 3.10+, FastAPI (`0.159.1`), Uvicorn ASGI (`0.54.0`)
* **ORM y validación:** SQLAlchemy (`2.1.6`), Pydantic v2 (`2.14.1`), `psycopg2-binary` (`2.9.13`)
* **Base de datos:** PostgreSQL 18 (MVCC + `SELECT ... FOR UPDATE`)
* **Frontend de validación (PoC):** HTML5, CSS3 y JavaScript ES6+ asíncrono (`fetch` + `Promise.all`)

---

## Instalación y puesta en marcha

### 1. Requisitos previos
* Python 3.10 o superior (`venv` y `pip`).
* PostgreSQL 18 activo en `localhost:5432`.

### 2. Crear la base de datos
```sql
CREATE DATABASE hotel_tfg_db WITH ENCODING = 'UTF8';
```
*(Las tablas, tipos `ENUM`, claves foráneas e índices B-Tree se crean automáticamente al arrancar FastAPI mediante `Base.metadata.create_all(bind=engine)`).*

### 3. Clonar e instalar dependencias

**Windows (PowerShell):**
```powershell
git clone https://github.com/MiguelP2004/TFG-Miguel_Pereira_Ortiz.git
cd TFG-Miguel_Pereira_Ortiz
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS (Bash):**
```bash
git clone https://github.com/MiguelP2004/TFG-Miguel_Pereira_Ortiz.git
cd TFG-Miguel_Pereira_Ortiz
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Configurar `DATABASE_URL` y arrancar el servidor

**Windows (PowerShell):**
```powershell
$env:DATABASE_URL="postgresql+psycopg2://postgres:TU_CONTRASEÑA@localhost:5432/hotel_tfg_db"
uvicorn main:app --reload
```

**Linux / macOS (Bash):**
```bash
export DATABASE_URL="postgresql+psycopg2://postgres:TU_CONTRASEÑA@localhost:5432/hotel_tfg_db"
uvicorn main:app --reload
```

---

## Puntos de acceso para verificación

* **Healthcheck:** `http://127.0.0.1:8000/`
* **Documentación interactiva OpenAPI 3.1 (Swagger UI):** `http://127.0.0.1:8000/docs`
* **Interfaz PoC y Laboratorio de Estrés Concurrente:** `http://127.0.0.1:8000/app`
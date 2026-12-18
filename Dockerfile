# Imagen de producción del POS: backend FastAPI + build del frontend (spec 001, RF-9 y RF-18).
# Se construye en la CI, nunca en el VPS:
#   docker build --build-arg COMPANY_NAME="<nombre del comercio>" -t mi-comercio:<sha> .
# COMPANY_NAME (variable de GitHub) es la única fuente del nombre del comercio (RF-26):
# nombra el header del frontend, el backend, la carpeta de logs y, en el VPS, los
# contenedores y volúmenes (deploy.sh lo lee de esta imagen).

# --- Etapa 1: build del frontend ---------------------------------------------
FROM node:20-alpine AS frontend
WORKDIR /src/frontend

# Primero solo los manifiestos: la capa de `npm ci` se reutiliza si no cambian.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
# Vite lo incrusta en el bundle al compilar (nombre del comercio en el header).
ARG COMPANY_NAME=POS
ENV VITE_COMPANY_NAME=${COMPANY_NAME}
RUN npm run build

# --- Etapa 2: dependencias de Python -----------------------------------------
FROM python:3.12-slim AS deps
WORKDIR /src

# Misma versión de Poetry que generó poetry.lock.
RUN pip install --no-cache-dir poetry==1.8.5

COPY backend/pyproject.toml backend/poetry.lock ./
# Solo las dependencias de producción, con hashes del lock.
RUN poetry export --only main -f requirements.txt -o requirements.txt \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# --- Etapa 3: imagen final ---------------------------------------------------
FROM python:3.12-slim

# El backend usa datetime.now() sin zona: la hora local del contenedor tiene que ser la de Argentina (RF-9).
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*
ENV TZ=America/Argentina/Buenos_Aires \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Usuario sin privilegios. Necesita HOME escribible: logging_config.py escribe en
# ~/.local/share/<comercio> (POS_COMPANY_NAME normalizado). /data/avatars es el punto de montaje del volumen
# `avatars` (AVATARS_DIR); un volumen nuevo hereda este dueño.
RUN useradd --system --create-home --home-dir /home/pos --shell /usr/sbin/nologin pos \
    && mkdir -p /data/avatars \
    && chown pos:pos /data/avatars

COPY --from=deps /opt/venv /opt/venv
# El código queda con dueño root: el proceso no puede modificarlo.
COPY backend/ /app/backend/
# app.py busca el bundle en <raíz>/frontend/dist relativo a su propia ruta.
COPY --from=frontend /src/frontend/dist /app/frontend/dist

# Nombre del comercio para el backend (título de /api/docs y carpeta de logs, RF-25):
# el mismo build arg que el frontend, sin reemplazos (RF-26). Va al final para que
# cambiarlo no invalide las capas anteriores.
ARG COMPANY_NAME=POS
ENV POS_COMPANY_NAME=${COMPANY_NAME}

USER pos
WORKDIR /app/backend
EXPOSE 8000
CMD ["python3", "main.py"]

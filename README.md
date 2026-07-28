# 🚀 Sistema de Gestión de Pólizas - IDEXUD

Este repositorio contiene el código fuente del sistema integrado de seguimiento de pólizas y gestión de cartera para la Oficina de Extensión-IDEXUD.

## 🛠️ Stack Tecnológico

- **Frontend:** SPA en React 18 con Vite 5 y Tailwind CSS.
- **Backend:** API REST con FastAPI (Python 3.14) ejecutado sobre Uvicorn.
- **Base de Datos:** PostgreSQL 16 (Alpine).
- **Infraestructura:** Despliegue de base de datos mediante Docker Compose.

## ⚙️ Configuración Previa (Variables de Entorno)

Para probar el sistema de manera local, asegúrate de configurar el archivo `.env.local` en la carpeta del frontend, especialmente para el manejo del acceso:

- **Entorno de desarrollo rápido:** Si la variable `VITE_KEYCLOAK_ENABLED=false`, el sistema funciona normal sin pedir credenciales.
- **Entorno con Autenticación Institucional:** Para habilitar el login, debes cambiar a `VITE_KEYCLOAK_ENABLED=true` y añadir las credenciales de la Universidad.

## 💻 ¿Cómo correr el programa en un PC local?

Actualmente, la base de datos está dockerizada, mientras que el backend y frontend se ejecutan localmente. Necesitarás tener instalados Docker, Python 3.14 y Node.js.

### 1. Levantar la Base de Datos (Docker)

La configuración de contenedores se encuentra dentro de la carpeta del backend.

- Abre una terminal en la raíz del proyecto y navega al backend:

```bash
cd idexud-backend
```

- Levanta los servicios de PostgreSQL y pgAdmin:

```bash
docker-compose up -d
```

### 2. Levantar el Backend (API REST)

En la misma terminal (dentro de `idexud-backend`), asegúrate de tener tu entorno virtual activo.

- Instala las dependencias si no lo has hecho:

```bash
pip install -r requirements.txt
```

- Inicia el servidor local apuntando al entrypoint correcto:

```bash
uvicorn app.main:app --reload
```

(La API quedará expuesta, por defecto, en el puerto 8000).

### 3. Levantar el Frontend (Interfaz Web)

Abre una nueva terminal en la raíz del proyecto y dirígete al frontend (ajusta el nombre de la carpeta según corresponda, ej: `cd idexud-frontend`).

- Instala los paquetes de Node:

```bash
npm install
```

- Arranca el entorno de desarrollo:

```bash
npm run dev
```

(La terminal te indicará la ruta de localhost para abrir la plataforma en tu navegador).

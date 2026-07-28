# 🚀 Sistema de Gestión de Pólizas - IDEXUD

Este repositorio contiene el código fuente del sistema integrado de seguimiento de pólizas y gestión de cartera para la Oficina de Extensión-IDEXUD.

## 🛠️ Stack Tecnológico

- **Frontend:** SPA en React 18 con Vite 5 y Tailwind CSS.
- **Backend:** API REST con FastAPI (Python 3.12) ejecutado sobre Uvicorn.
- **Base de Datos:** PostgreSQL 15.
- **Infraestructura:** Despliegue mediante contenedores Docker y Docker Compose.

## ⚙️ Configuración Previa (Variables de Entorno)

Para probar el sistema de manera local, asegúrate de configurar el archivo `.env.local` en el frontend, especialmente para el manejo del acceso:

- **Entorno de desarrollo rápido:** Si la variable `VITE_KEYCLOAK_ENABLED=false`, el sistema funciona normal sin pedir credenciales.
- **Entorno con Autenticación Institucional:** Para habilitar el login, debes cambiar a `VITE_KEYCLOAK_ENABLED=true` y añadir las credenciales de la Universidad.

## 💻 ¿Cómo correr el programa en un PC local?

Tienes dos opciones para ejecutar el proyecto en tu máquina. Se recomienda usar Docker para evitar conflictos de dependencias.

### Opción 1: Usando Docker (Recomendado)

Si tienes Docker instalado en tu equipo, levantar todo el ecosistema (Base de datos, Backend y Frontend) toma un solo comando:

1. Clona este repositorio y abre una terminal en la carpeta raíz.
2. Ejecuta el siguiente comando:

```bash
docker-compose up --build
```

El sistema descargará las imágenes necesarias y levantará la aplicación de forma automática.

### Opción 2: Ejecución Manual

Si prefieres correr los servicios por separado en tu máquina, necesitas tener instalados Python 3.12 y Node.js:

**1. Levantar el Backend (API REST)**

- Abre una terminal y dirígete a la carpeta del backend.
- Instala las dependencias del proyecto:

```bash
pip install -r requirements.txt
```

- Inicia el servidor local:

```bash
uvicorn main:app --reload
```

(La API quedará expuesta, por defecto, en el puerto 8000).

**2. Levantar el Frontend (Interfaz Web)**

- Abre una nueva terminal y dirígete a la carpeta del frontend.
- Instala los paquetes de Node:

```bash
npm install
```

- Arranca el entorno de desarrollo:

```bash
npm run dev
```

(La terminal te indicará la ruta de localhost para abrir la plataforma en tu navegador).

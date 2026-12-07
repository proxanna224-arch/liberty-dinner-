# Liberty Diner — Sistema Web de Pedidos y Cocina

Sistema web para una hamburguesería con dos roles (Administrador y Cocina), flujo completo de pedidos, tickets, persistencia, historial y reportes.

## Arquitectura de despliegue

- Frontend: HTML5 + CSS3 + Jinja2
- Backend: Python + Flask
- Servidor de producción: Gunicorn
- Base local: SQLite
- Base de producción: PostgreSQL
- Hosting: Render
- Repositorio: GitHub

## Flujo principal

`Admin crea pedido → Pendiente → Cocina inicia → En preparación → Cocina finaliza → Lista → Admin entrega → Entregada`

## Credenciales demo

- Administrador: `admin` / `admin123`
- Cocina: `cocina` / `cocina123`

> Para una entrega académica estas credenciales permiten demostrar el flujo. En un proyecto real deben cambiarse y las contraseñas deben almacenarse con hash.

## Ejecución local

### 1. Crear entorno

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. Ejecutar

```bash
python app.py
```

Abrir `http://127.0.0.1:5000`.

Si `DATABASE_URL` está vacía, se utiliza SQLite automáticamente.

## PostgreSQL local

Si se desea probar PostgreSQL antes de desplegar, definir:

```bash
DATABASE_URL=postgresql://usuario:password@host:5432/liberty_diner
SECRET_KEY=una-clave-secreta
```

La aplicación detecta `DATABASE_URL` y cambia automáticamente de SQLite a PostgreSQL.

## GitHub

```bash
git init
git add .
git commit -m "feat: prepare Liberty Diner for production deployment"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/liberty-diner.git
git push -u origin main
```

Nunca subas `.env`, contraseñas reales, claves secretas ni bases SQLite con información real.

## Render

La aplicación incluye `render.yaml`, por lo que puede desplegarse como Blueprint.

### Opción A — Blueprint recomendado

1. Subir el repositorio a GitHub.
2. Entrar a Render y conectar GitHub.
3. Crear un nuevo Blueprint y seleccionar el repositorio.
4. Render leerá `render.yaml` y creará el Web Service y PostgreSQL.
5. Verificar que `DATABASE_URL` y `SECRET_KEY` estén presentes.
6. Ejecutar el deploy.
7. Abrir la URL pública `https://<tu-servicio>.onrender.com`.

### Opción B — Dashboard manual

Web Service:

- Runtime: Python 3
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
- Branch: `main`

Database:

- Crear PostgreSQL en Render.
- Copiar su connection string a `DATABASE_URL` del Web Service.
- Crear `SECRET_KEY` segura.

## Variables de entorno de producción

```text
SECRET_KEY=<generada por Render>
DATABASE_URL=<connection string de PostgreSQL>
FLASK_DEBUG=0
```

No guardar estos valores en GitHub.

## Persistencia

En producción no se usa SQLite. PostgreSQL mantiene los pedidos y estados fuera del filesystem efímero del servicio web.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest -q
```

Las pruebas utilizan SQLite temporal para aislar cada caso. Para la evidencia de QA de la entrega también se deben ejecutar pruebas funcionales contra la URL pública desplegada.

## Entregables sugeridos

- URL del repositorio GitHub.
- URL pública de Render.
- Credenciales demo.
- Documento de plan/procedimiento/casos de prueba.
- Evidencias de pruebas sobre el sitio desplegado.
- Reporte de defectos, si aplica.

## Nota sobre Render Free

El servicio web gratuito puede entrar en suspensión por inactividad y el PostgreSQL gratuito tiene una ventana de disponibilidad limitada. Para una demostración académica temporal puede ser suficiente; para mantener el sistema disponible durante periodos largos, revisar el plan vigente de Render.

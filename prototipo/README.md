# Prototipo · Sistema de Gestión de Biblioteca (Django)

## Instalación manual

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate     Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # Windows: copy .env.example .env

python manage.py makemigrations usuarios catalogo circulacion auditoria incidencias
python manage.py migrate
python manage.py cargar_demo         # usuarios, títulos y préstamos de ejemplo
python manage.py runserver
```

> Después del primer `makemigrations`, suban la carpeta `migrations/` de cada app al repositorio. Así quien clone el proyecto solo tendrá que ejecutar `migrate`.

## Pruebas automatizadas

```bash
python manage.py test -v 2                     # todas (79)
python manage.py test circulacion -v 2         # solo un módulo
```

Los casos están documentados en `docs/04_casos_prueba/Casos_Prueba_Eva4.xlsx`. Cada método de prueba tiene un comentario con su ID (por ejemplo `# PRE-02 (RF-12)`).

## Tareas programadas

Recordatorios, avisos de atraso, vencimiento de reservas y cierre de suspensiones:

```bash
python manage.py procesar_tareas
```

En producción se programa una vez al día (cron o Programador de tareas). Para la demostración también hay un botón en **Sanciones → Notificaciones → "Ejecutar tareas programadas ahora"**.

Mientras no se configure `EMAIL_HOST` en `.env`, los correos se imprimen en la consola donde corre `runserver`.

## Módulos y rutas principales

| Ruta | Quién | Qué |
|---|---|---|
| `/catalogo/` | Todos (sin login) | Búsqueda por título, autor, categoría o ISBN |
| `/cuentas/registro/` | Visitante | Solicitud de registro como socio |
| `/cuentas/mi-cuenta/` | Socio | Préstamos, renovación, reservas y multas |
| `/circulacion/prestamos/nuevo/` | Bibliotecario | Registrar un préstamo (RUT + código) |
| `/circulacion/devoluciones/` | Bibliotecario | Devolución con cálculo de multa y suspensión |
| `/circulacion/reservas/`, `/circulacion/sanciones/` | Bibliotecario | Reservas, multas y suspensiones |
| `/cuentas/socios/` | Bibliotecario | CRUD de socios y aprobación de solicitudes |
| `/reportes/` | Bibliotecario | Estadísticas, historial y exportación CSV |
| `/incidencias/` | Bibliotecario (todos pueden reportar) | Registro de bugs |
| `/cuentas/personal/`, `/cuentas/parametros/`, `/auditoria/` | Administrador | Personal, reglas de negocio y auditoría |

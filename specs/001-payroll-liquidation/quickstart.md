# Quickstart: App de Liquidación de Sueldos

**Branch**: `001-payroll-liquidation` | **Date**: 2026-05-24

## Prerequisites

- Python 3.11+
- pip
- Git

## Setup (Desarrollo)

```bash
# 1. Clonar e instalar dependencias
git clone <repo-url>
cd Payroll
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env con valores locales (ver sección Configuration)

# 3. Inicializar base de datos
python manage.py migrate
python manage.py loaddata payroll/fixtures/initial_data.json

# 4. Crear superusuario (primer administrador)
python manage.py createsuperuser

# 5. Iniciar servidor de desarrollo
python manage.py runserver

# App disponible en http://localhost:8000
```

## Configuration (`.env`)

```bash
# Django
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Base de datos (por defecto SQLite en desarrollo)
DATABASE_URL=sqlite:///db.sqlite3

# Email SMTP (usar consola backend en desarrollo)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
EMAIL_HOST=smtp.ejemplo.com
EMAIL_PORT=587
EMAIL_HOST_USER=tu-email@ejemplo.com
EMAIL_HOST_PASSWORD=tu-contraseña
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=no-reply@tuempresa.com

# Sesión
SESSION_COOKIE_AGE=3600    # segundos de inactividad
```

**Nota desarrollo**: Con `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` los emails se imprimen en consola sin enviarse realmente.

## requirements.txt

```
django==4.2.*
reportlab>=4.0
django-environ>=0.11
pytest-django>=4.7
pytest>=7.4
```

## Running Tests

```bash
# Todos los tests
pytest

# Tests específicos
pytest tests/test_calculator.py
pytest tests/test_document.py
pytest tests/test_mailer.py

# Con cobertura
pytest --cov=payroll tests/
```

## Project Structure (quick reference)

```
payroll/services/calculator.py    # motor de cálculo (función pura)
payroll/services/document.py      # generación PDF (reportlab)
payroll/services/mailer.py        # envío email (django.core.mail)
payroll/models.py                 # todos los modelos Django
payroll/views/                    # vistas por sección funcional
payroll/templates/payroll/        # templates Bootstrap 5
config/settings.py                # configuración Django
tests/                            # suite de tests
```

## First Use (flujo típico)

1. Login → Dashboard
2. **Configuración** → completar datos empresa y parámetros legales (IMM, UTM, tramos impuesto)
3. **Empleados** → registrar empleados con sus datos AFP/ISAPRE/cesantía
4. **Liquidaciones** → crear liquidación del período:
   - Seleccionar empleado → ingresar período
   - Sistema solicita valor UF si es primera liquidación del mes
   - Ingresar sueldo base; sistema calcula automáticamente
   - Revisar desglose → Guardar (estado: Borrador)
5. **Descargar PDF** o **Enviar por email** individualmente
6. **Envío Masivo** → seleccionar período → confirmar lista → ejecutar

## Production Deployment Notes

- Cambiar `DATABASE_URL` a PostgreSQL: `postgres://user:pass@host:5432/payroll_db`
- Configurar `DEBUG=False`, `SECRET_KEY` segura
- Servir archivos estáticos con `python manage.py collectstatic` + Nginx/WhiteNoise
- Usar SMTP real en `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`

# Payroll Constitution

## Core Principles

### I. Cálculo Correcto y Auditable
El motor de cálculo de sueldos es el núcleo del sistema. Cada cálculo debe ser determinista, reproducible y trazable: dado un conjunto de entradas, siempre produce el mismo resultado. Toda fórmula (bruto, descuentos, neto) debe estar centralizada en un único módulo de dominio sin efectos secundarios.

### II. Generación de Liquidación como Documento
Cada liquidación produce un archivo adjuntable (PDF). El documento debe incluir: nombre del empleado, período, sueldo bruto, detalle de descuentos (impuestos, seguridad social, otros) y sueldo neto. La generación del documento es independiente del envío.

### III. Envío por Email Confiable
El sistema envía el archivo de liquidación al empleado por email. El envío usa SMTP configurable vía variables de entorno. El módulo de email recibe el archivo generado como entrada y no conoce la lógica de cálculo. Errores de envío se reportan explícitamente sin silenciarlos.

### IV. Simplicidad Primero (YAGNI)
Implementar solo lo necesario para calcular sueldos y enviar liquidaciones. El sistema incluye dos frontends:

1. **CRUD de empleados y liquidaciones**: formularios para crear, editar y eliminar empleados, y visualizar el detalle de cada liquidación (período, sueldo bruto, descuentos por impuestos, seguridad social y otros, y sueldo neto).
2. **Envío manual de liquidación**: vista con selector de empleado y período que permite disparar el envío del PDF por email con un botón de confirmación.

Sin API REST. El Django Admin puede usarse como respaldo administrativo, pero no reemplaza los frontends propios.

### V. Testeabilidad
Las tres capas (cálculo, generación de documento, envío de email) son módulos independientes y testeables por separado. El módulo de email usa una interfaz mockeable para pruebas sin envío real.

## Stack Tecnológico

- **Lenguaje**: Python 3.11+
- **Framework**: Django 4.2
- **Base de datos**: SQLite (desarrollo) / PostgreSQL (producción)
- **Generación de PDF**: `reportlab` o `weasyprint`
- **Email**: Django email backend (`django.core.mail`) con SMTP configurable
- **Tests**: `pytest-django`
- **Configuración**: variables de entorno vía `django-environ`

No agregar dependencias externas sin justificación explícita.

## Estructura del Proyecto

```
payroll/                  # Django app principal
  models.py               # Employee, Payslip (Django ORM)
  services/
    calculator.py         # lógica pura de cálculo
    document.py           # generación del PDF de liquidación
    mailer.py             # envío por email vía django.core.mail
  views.py                # vistas para generar y enviar liquidaciones
  admin.py                # administración de empleados y liquidaciones
  urls.py
manage.py
config/
  settings.py
  urls.py
tests/
  test_calculator.py
  test_document.py
  test_mailer.py
```

## Governance

Esta constitución define el alcance mínimo viable. Cualquier expansión (multi-empresa, base de datos, UI web) requiere una nueva feature con spec propia. La constitución prevalece sobre cualquier preferencia de implementación puntual.

**Version**: 1.0.0 | **Ratified**: 2026-05-20 | **Last Amended**: 2026-05-20

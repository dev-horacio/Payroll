# Implementation Plan: App de Liquidación de Sueldos

**Branch**: `001-payroll-liquidation` | **Date**: 2026-05-24 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-payroll-liquidation/spec.md`

## Summary

App de Liquidación de Sueldos — aplicación web interna para RRHH que permite gestionar empleados, calcular liquidaciones mensuales conforme a la legislación chilena (AFP, ISAPRE, cesantía, impuesto segunda categoría), generar PDFs de liquidación y enviarlos por email individual o masivo. El motor de cálculo es una función pura determinista; la generación de documentos y el envío de email son módulos independientes testeables. Frontend con Django templates + Bootstrap 5 y sidebar persistente.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: Django 4.2, Bootstrap 5, reportlab (PDF), django-environ (config)

**Storage**: SQLite (desarrollo) / PostgreSQL (producción)

**Testing**: pytest-django

**Target Platform**: Linux server (aplicación web interna, uso local o intranet)

**Project Type**: Web application (Django multi-page templates, sin REST API)

**Performance Goals**: Cálculo de liquidación < 3 segundos; generación PDF < 5 segundos; envío individual < 10 segundos; envío masivo de 50 liquidaciones < 2 minutos

**Constraints**: Sin API REST; solo Django templates; SMTP configurable vía variables de entorno; sin integración con sistemas externos; sin multi-empresa en v1

**Scale/Scope**: ~50 empleados por empresa, empresa única, múltiples cuentas de administrador

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Estado | Evidencia |
|-----------|--------|-----------|
| **I. Cálculo Correcto y Auditable** | ✅ PASS | `payroll/services/calculator.py` — función pura sin efectos secundarios; todas las fórmulas centralizadas (FR-005) |
| **II. Generación de Liquidación como Documento** | ✅ PASS | `payroll/services/document.py` — módulo independiente; recibe liquidación calculada como entrada, devuelve PDF |
| **III. Envío por Email Confiable** | ✅ PASS | `payroll/services/mailer.py` — recibe archivo PDF como entrada, usa `django.core.mail` con SMTP configurable; errores reportados explícitamente |
| **IV. Simplicidad Primero (YAGNI)** | ✅ PASS | Django templates + Bootstrap 5; dos frontends propios (CRUD empleados/liquidaciones + envío manual); sin REST API; Django Admin como respaldo |
| **V. Testeabilidad** | ✅ PASS | Tres capas independientes con interfaces mockeables; `pytest-django` |

**Resultado**: Todos los gates pasan. Sin violaciones justificadas requeridas.

## Project Structure

### Documentation (this feature)

```text
specs/001-payroll-liquidation/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   ├── calculator.md
│   ├── document.md
│   ├── mailer.md
│   └── ui-views.md
└── tasks.md             # Phase 2 output (/speckit-tasks command)
```

### Source Code (repository root)

```text
payroll/                        # Django app principal
  models.py                     # Employee, Liquidacion, LiquidacionItem,
  │                             #   EmailLog, PeriodoUF, ConfiguracionEmpresa,
  │                             #   ParametrosLegales
  services/
    calculator.py               # cálculo puro (AFP, ISAPRE, cesantía, impuesto renta)
    document.py                 # generación PDF (reportlab)
    mailer.py                   # envío email (django.core.mail)
  forms.py                      # formularios Django (Employee, Liquidacion, etc.)
  views/
    dashboard.py
    employees.py
    liquidations.py
    send.py
    settings.py
  urls.py
  admin.py                      # respaldo administrativo
  templates/
    payroll/
      base.html                 # layout base con sidebar persistente (Bootstrap 5)
      dashboard.html
      employees/
        list.html
        detail.html
        form.html
      liquidations/
        list.html
        detail.html
        form.html
      send/
        individual.html
        bulk_confirm.html
        bulk_progress.html
        bulk_results.html
      settings/
        index.html

config/
  settings.py
  urls.py

manage.py
.env.example

static/
  css/
  js/

tests/
  test_calculator.py
  test_document.py
  test_mailer.py
  test_views.py
  test_models.py
```

**Structure Decision**: Single Django project (Option 1). Estructura definida en constitución; vistas divididas en módulos bajo `payroll/views/` para claridad. Templates organizados por sección funcional.

## Complexity Tracking

> No hay violaciones de constitución que justificar.

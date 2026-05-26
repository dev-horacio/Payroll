# Tasks: App de Liquidación de Sueldos

**Input**: Design documents from `/specs/001-payroll-liquidation/`

**Prerequisites**: [plan.md](plan.md) · [spec.md](spec.md) · [data-model.md](data-model.md) · [contracts/](contracts/) · [research.md](research.md)

**Tests**: Tests incluidos para los tres módulos de servicio (calculator, document, mailer) por requerimiento de Constitución — Principio V: Testeabilidad.

**Organization**: Tasks organizadas por user story. Cada fase es un incremento independiente y demostrable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Puede ejecutarse en paralelo (archivos distintos, sin dependencias incompletas)
- **[Story]**: User story al que pertenece el task (US1–US5)
- Todas las tasks incluyen path exacto del archivo

---

## Phase 1: Setup (Infraestructura Base)

**Purpose**: Inicializar el proyecto Django y configurar el entorno de desarrollo

- [X] T001 Inicializar proyecto Django: `django-admin startproject config .` y crear app `python manage.py startapp payroll`
- [X] T002 Crear `config/settings.py` con django-environ: DATABASE_URL, SECRET_KEY, ALLOWED_HOSTS, INSTALLED_APPS, AUTH_PASSWORD_VALIDATORS, LOGIN_URL, SESSION_COOKIE_AGE, EMAIL_* vars
- [X] T003 [P] Crear `requirements.txt` con versiones fijadas: django==4.2.*, reportlab>=4.0, django-environ>=0.11, pytest-django>=4.7, pytest>=7.4
- [X] T004 [P] Crear `.env.example` con todas las variables requeridas (DATABASE_URL, SECRET_KEY, EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_TLS, DEFAULT_FROM_EMAIL, SESSION_COOKIE_AGE)
- [X] T005 [P] Configurar pytest-django: crear `pytest.ini` con `DJANGO_SETTINGS_MODULE=config.settings` y `tests/conftest.py` con fixture de DB

**Checkpoint**: `python manage.py check` pasa sin errores; `pytest` ejecuta sin importar fallos.

---

## Phase 2: Foundational (Prerequisitos Bloqueantes)

**Purpose**: Modelos, autenticación, URL routing y layout base — DEBE completarse antes de cualquier user story

**⚠️ CRÍTICO**: Ningún user story puede comenzar hasta completar esta fase.

- [X] T006 Definir todos los modelos en `payroll/models.py`: Empleado (con EmployeeManager para activo/inactivo), PeriodoUF, Liquidacion (con estados Borrador/Enviada), LiquidacionItem, EmailLog, ConfiguracionEmpresa, ParametrosLegales, TramosImpuesto — conforme a `data-model.md`
- [X] T007 Crear y aplicar migración inicial: `python manage.py makemigrations payroll && python manage.py migrate`
- [X] T008 [P] Crear `payroll/fixtures/initial_data.json` con ParametrosLegales (IMM 2026), TramosImpuesto (tabla SII UTM 2026) y ConfiguracionEmpresa vacía; cargar con `python manage.py loaddata`
- [X] T009 [P] Implementar validador de contraseña en `payroll/auth_validators.py` (mínimo 8 chars, al menos 1 letra y 1 número) y registrarlo en `config/settings.py` bajo `AUTH_PASSWORD_VALIDATORS`
- [X] T010 [P] Crear `payroll/templates/payroll/base.html` con Bootstrap 5 CDN, sidebar persistente con 5 ítems (Dashboard, Empleados, Liquidaciones, Envío, Configuración), bloque de mensajes Bootstrap y bloque `{% block content %}`
- [X] T011 [P] Crear template de login/logout en `payroll/templates/registration/login.html` con formulario Bootstrap centrado
- [X] T012 [P] Configurar URL routing: `payroll/urls.py` con namespaces (employees, liquidations, send, settings) y `config/urls.py` incluyendo payroll y auth URLs
- [X] T013 [P] Registrar todos los modelos en `payroll/admin.py` con `list_display`, `search_fields` y `list_filter` básicos
- [X] T014 [P] Crear estructura de vistas: paquete `payroll/views/` con archivos vacíos `__init__.py`, `dashboard.py`, `employees.py`, `liquidations.py`, `send.py`, `settings.py`

**Checkpoint**: `python manage.py runserver` levanta; `/login/` redirige al formulario; `/admin/` muestra todos los modelos.

---

## Phase 3: User Story 1 - Gestión de Empleados (Priority: P1) 🎯 MVP

**Goal**: El administrador puede crear, ver, editar y eliminar (soft delete) empleados con validación de RUT chileno.

**Independent Test**: Crear un empleado con RUT válido → verificar que aparece en el listado → editar su cargo → eliminar → verificar que desaparece del listado activo → activar "Mostrar eliminados" → reactivar → verificar que vuelve al listado.

### Implementation

- [X] T015 [P] [US1] Implementar validador RUT chileno (formato + módulo 11 dígito verificador) en `payroll/validators.py`
- [X] T016 [P] [US1] Crear `EmpleadoForm` en `payroll/forms.py` con todos los campos del modelo Empleado, usando el validador RUT de T015
- [X] T017 [US1] Implementar vistas de empleados en `payroll/views/employees.py`: `EmployeeListView` (con filtro `?mostrar_eliminados=1`), `EmployeeDetailView`, `EmployeeCreateView`, `EmployeeUpdateView`, `employee_delete` (soft delete), `employee_reactivate`
- [X] T018 [US1] Crear templates de empleados: `payroll/templates/payroll/employees/list.html` (tabla con filtro y acciones), `detail.html` (perfil completo + historial liquidaciones), `form.html` (formulario Bootstrap con todos los campos)

**Checkpoint**: CRUD completo de empleados funcional. Soft delete opera correctamente. Filtro "Mostrar eliminados" y reactivación funcionan. Validación de RUT rechaza formatos inválidos y dígitos verificadores incorrectos.

---

## Phase 4: User Story 2 - Cálculo y Registro de Liquidación (Priority: P2)

**Goal**: El administrador puede crear una liquidación mensual; el sistema calcula automáticamente AFP, ISAPRE, cesantía, impuesto renta y sueldo neto conforme a legislación chilena.

**Independent Test**: Crear una liquidación para un empleado existente con sueldo base $800.000 y 2 días de ausencia → verificar que el sistema calcula AFP (~10% + comisión), ISAPRE (~7%), cesantía (0.6%), impuesto renta según tabla UTM, gratificación legal (25% tope 4.75 IMM), y sueldo neto; verificar que no se puede crear segunda liquidación para el mismo empleado/período.

### Implementation

- [X] T019 [P] [US2] Implementar `calcular_liquidacion(input: CalculatorInput) -> CalculatorResult` en `payroll/services/calculator.py`: 9 pasos del FR-005 (descuento proporcional, gratificación, base imponible, tope 90 UF, AFP, ISAPRE/adicional, cesantía, impuesto renta, sueldo líquido) — función pura sin acceso a DB
- [X] T020 [P] [US2] Escribir tests unitarios del calculator en `tests/test_calculator.py` cubriendo: tope 90 UF, gratificación con tope IMM, descuento proporcional por ausencias, cálculo AFP con comisión, adicional ISAPRE vs Fonasa, impuesto renta sobre tramos (Principio V Constitución)
- [X] T021 [P] [US2] Crear `PeriodoUFForm`, `LiquidacionForm` y `LiquidacionItemFormSet` (haberes no imponibles extra + otros descuentos) en `payroll/forms.py`
- [X] T022 [US2] Implementar vistas de liquidaciones en `payroll/views/liquidations.py`: `LiquidacionListView` (con filtros mes/año/estado), `LiquidacionDetailView`, `LiquidacionCreateView` (pre-carga defaults del empleado, solicita valor UF si no existe el período, llama a calculator al guardar, alerta si ya existe liquidación del período), `LiquidacionUpdateView` (bloqueada si estado=Enviada)
- [X] T023 [US2] Crear templates de liquidaciones: `payroll/templates/payroll/liquidations/list.html` (tabla con filtros), `detail.html` (desglose completo haberes/descuentos/neto), `form.html` (formulario con formsets para ítems extra, muestra advertencia si sueldo < IMM)

**Checkpoint**: Creación de liquidación calcula valores correctamente. Desglose visible en detail. Impide duplicados por empleado/período. Tests de calculator pasan todos.

---

## Phase 5: User Story 3 - Descarga de Liquidación en PDF (Priority: P3)

**Goal**: El administrador puede descargar la liquidación de un empleado como archivo PDF con el formato oficial chileno.

**Independent Test**: Descargar PDF de una liquidación existente → verificar que el archivo contiene razón social, nombre empleado, período, desglose haberes/descuentos y sueldo neto coincidentes con los valores en pantalla.

### Implementation

- [X] T024 [P] [US3] Implementar `generar_pdf_liquidacion(data: DocumentInput) -> bytes` en `payroll/services/document.py` usando reportlab: layout A4 con encabezado empresa, datos empleado, período, tablas haberes imponibles/no imponibles, tabla descuentos y sueldo líquido — conforme a `contracts/document.md`
- [X] T025 [P] [US3] Escribir tests unitarios de generación PDF en `tests/test_document.py`: verificar que el PDF contiene nombre empleado, período, y que los montos clave aparecen en el contenido binario (Principio V Constitución)
- [X] T026 [US3] Implementar vista de descarga PDF en `payroll/views/liquidations.py`: `liquidation_pdf(request, pk)` → construye `DocumentInput` desde la liquidación → llama a `generar_pdf_liquidacion` → devuelve `FileResponse` con `Content-Disposition: attachment; filename="liquidacion_{rut}_{anio}{mes:02d}.pdf"`

**Checkpoint**: El botón "Descargar PDF" en la pantalla de detalle descarga un PDF válido. El PDF contiene todos los datos del desglose. Tests de document.py pasan todos.

---

## Phase 6: User Story 4 - Envío Individual de Liquidación por Email (Priority: P4)

**Goal**: El administrador puede enviar la liquidación de un empleado específico a su correo registrado con un clic.

**Independent Test**: Enviar liquidación de un empleado con email registrado → verificar que aparece confirmación de éxito, la liquidación cambia a estado Enviada y no se puede editar. Intentar enviar liquidación de empleado sin email → verificar que aparece mensaje de error claro.

### Implementation

- [X] T027 [P] [US4] Implementar `enviar_liquidacion(pdf_bytes, filename, email_destino, nombre_empleado, periodo_label, connection=None) -> EnvioResult` en `payroll/services/mailer.py` usando `django.core.mail.EmailMessage` — conforme a `contracts/mailer.md`
- [X] T028 [P] [US4] Escribir tests unitarios del mailer en `tests/test_mailer.py` usando `django.core.mail.backends.locmem.EmailBackend` como mock: verificar que el email contiene el PDF adjunto, que errores SMTP devuelven `EnvioResult.exitoso=False`, que `ValueError` se lanza con email vacío (Principio V Constitución)
- [X] T029 [US4] Implementar vista de envío individual en `payroll/views/liquidations.py`: `liquidation_send(request, pk)` → verifica email del empleado → genera PDF → llama a `enviar_liquidacion` → crea `EmailLog` → marca liquidación como Enviada → redirige a detail con mensaje de éxito o error
- [X] T030 [US4] Actualizar `payroll/templates/payroll/liquidations/detail.html`: mostrar botón "Enviar por email" (solo si Borrador y empleado tiene email), mostrar badge de estado Borrador/Enviada, mostrar historial de envíos (EmailLog)

**Checkpoint**: Envío individual funcional. Liquidación queda en estado Enviada y no se puede editar. Sin email → mensaje de error. Tests de mailer.py pasan todos.

---

## Phase 7: User Story 5 - Envío Masivo de Liquidaciones (Priority: P5)

**Goal**: El administrador puede enviar todas las liquidaciones en estado Borrador de un período con una sola acción, con pantalla de confirmación y progreso en tiempo real.

**Independent Test**: Con 2+ empleados con liquidaciones Borrador en el mismo período → iniciar envío masivo → verificar pantalla de confirmación muestra lista correcta → confirmar → verificar progreso en tiempo real (X de Y emails) → verificar reporte final con enviados exitosos, fallidos y omitidos.

### Implementation

- [X] T031 [US5] Agregar `enviar_liquidaciones_bulk(envios, progress_callback=None, connection=None) -> list[EnvioResult]` a `payroll/services/mailer.py`: itera `envios`, llama a `enviar_liquidacion` individual, invoca `progress_callback(sent, total)` tras cada resultado — reutiliza lógica de T027
- [X] T032 [US5] Implementar vistas de envío masivo en `payroll/views/send.py`: `BulkSendIndexView` (selector período), `bulk_send_confirm` (lista destinatarios + omitidas + sin email), `bulk_send_execute` (lanza proceso, guarda estado en sesión), `bulk_send_stream` (SSE con `StreamingHttpResponse`, emite `data: {"sent":X,"total":Y,"done":false/true}`), `bulk_send_results` (resumen final)
- [X] T033 [US5] Crear templates de envío masivo: `payroll/templates/payroll/send/index.html` (formulario selector período), `bulk_confirm.html` (tabla destinatarios + botón confirmar/cancelar), `bulk_progress.html` (barra de progreso Bootstrap + JS EventSource para SSE), `bulk_results.html` (tabla resumen exitosos/fallidos/omitidos)

**Checkpoint**: Envío masivo completo: confirmación previa muestra lista correcta, progreso se actualiza en tiempo real, reporte final correcto. Liquidaciones ya Enviadas se omiten automáticamente.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Dashboard, Configuración, y mejoras transversales

- [X] T034 [P] Implementar `DashboardView` en `payroll/views/dashboard.py`: cuenta empleados activos, cuenta liquidaciones del período actual por estado (Borrador/Enviada), pasa contexto a template
- [X] T035 [P] Crear `payroll/templates/payroll/dashboard.html`: tarjetas Bootstrap con métricas (total empleados activos, liquidaciones Borrador, liquidaciones Enviadas), accesos rápidos (botones) a Empleados, Liquidaciones, Envío
- [X] T036 [P] Implementar vistas de configuración en `payroll/views/settings.py`: `SettingsIndexView` (tabs Bootstrap), subvistas para ConfiguracionEmpresa, ParametrosLegales, TramosImpuesto (formset), PeriodoUF (lista + form), configuración SMTP (prueba de conexión opcional)
- [X] T037 [P] Crear `payroll/templates/payroll/settings/index.html` con tabs Bootstrap: Empresa | Parámetros Legales | Tramos Impuesto | Períodos UF
- [X] T038 Agregar `@login_required` a todas las vistas que aún no lo tengan; verificar que `/login/` redirige correctamente desde cualquier URL sin autenticar
- [X] T039 Agregar advertencia sueldo mínimo en `payroll/views/liquidations.py`: si sueldo base ajustado < IMM vigente → `messages.warning` (no bloquea)
- [X] T040 Cargar fixture inicial: `python manage.py loaddata payroll/fixtures/initial_data.json` y verificar que la tabla de tramos y el IMM están correctamente cargados
- [X] T041 Ejecutar validación completa del quickstart: setup → migrate → createsuperuser → runserver → flujo completo de los 5 user stories en el servidor local

**Checkpoint**: La aplicación completa es navegable: dashboard, CRUD empleados, crear/calcular/descargar/enviar liquidaciones individualmente y en masa, configuración accesible. `pytest` pasa todos los tests.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sin dependencias — comenzar inmediatamente
- **Foundational (Phase 2)**: Requiere Phase 1 completa — **BLOQUEA todos los user stories**
- **User Stories (Phases 3–7)**: Requieren Phase 2 completa; pueden avanzar en orden de prioridad
  - US2 (Phase 4) requiere US1 (Phase 3) solo para tener empleados de prueba disponibles
  - US3 (Phase 5) es independiente de US2 pero comparte vistas de liquidaciones
  - US4 (Phase 6) requiere US3 (PDF generado) y US2 (liquidación existente)
  - US5 (Phase 7) requiere US4 completa (mailer service existente)
- **Polish (Phase 8)**: Requiere todas las user stories completadas

### User Story Dependencies

- **US1 (P1)**: Comienza tras Phase 2 — sin dependencias de otras stories
- **US2 (P2)**: Comienza tras Phase 2 — necesita empleados (US1) para pruebas pero no para implementación
- **US3 (P3)**: Comienza tras Phase 2 — modelos de liquidación ya existentes (US2)
- **US4 (P4)**: Requiere US2 (Liquidacion model) + US3 (document service)
- **US5 (P5)**: Requiere US4 (mailer service individual)

### Within Each User Story

- Servicios antes que vistas
- Tests de servicio antes (o en paralelo) con la implementación del servicio
- Vistas antes que templates
- Story completa antes de mover a siguiente prioridad

### Parallel Opportunities

- Dentro de Phase 1: T003, T004, T005 en paralelo
- Dentro de Phase 2: T008–T014 todos en paralelo entre sí (tras T007)
- Dentro de US1: T015, T016 en paralelo → luego T017 → T018
- Dentro de US2: T019 y T020 en paralelo; T021 en paralelo con T019/T020; luego T022 → T023
- Dentro de US3: T024 y T025 en paralelo → luego T026
- Dentro de US4: T027 y T028 en paralelo → luego T029 → T030
- Dentro de Phase 8: T034–T037 todos en paralelo

---

## Parallel Example: User Story 2

```bash
# Lanzar en paralelo:
Task T019: "Implement calculator service in payroll/services/calculator.py"
Task T020: "Write calculator unit tests in tests/test_calculator.py"
Task T021: "Create LiquidacionForm and LiquidacionItemFormSet in payroll/forms.py"

# Tras completar T019/T021:
Task T022: "Implement liquidation views in payroll/views/liquidations.py"

# Tras T022:
Task T023: "Create liquidation templates in payroll/templates/payroll/liquidations/"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Setup
2. Completar Phase 2: Foundational (CRÍTICO — bloquea todo)
3. Completar Phase 3: User Story 1 (Gestión de Empleados)
4. **STOP y VALIDAR**: CRUD de empleados funcional, RUT validado, soft delete operativo
5. Demo/deploy si está listo

### Incremental Delivery

1. Setup + Foundational → Entorno listo
2. US1 → Gestión empleados (MVP) → Demo
3. US2 → Cálculo liquidaciones → Demo (valor central del sistema)
4. US3 → Descarga PDF → Demo (documento legal)
5. US4 → Envío individual email → Demo
6. US5 → Envío masivo → Demo completo
7. Polish → Dashboard + Configuración

### Single Developer Strategy

```
Semana 1: Phase 1 + Phase 2 + Phase 3 (US1)
Semana 2: Phase 4 (US2) — motor de cálculo + tests
Semana 3: Phase 5 (US3) + Phase 6 (US4)
Semana 4: Phase 7 (US5) + Phase 8 (Polish)
```

---

## Notes

- [P] tasks = archivos distintos, sin dependencias incompletas entre sí
- [Story] label mapea cada task a su user story para trazabilidad
- Cada user story es completable y verificable independientemente
- Tests del calculator, document y mailer son requeridos por Principio V de la Constitución
- El calculator (`payroll/services/calculator.py`) es función pura — nunca accede a DB
- El document service (`payroll/services/document.py`) recibe datos ya calculados — nunca accede a DB
- El mailer service (`payroll/services/mailer.py`) recibe PDF ya generado — no conoce la lógica de cálculo
- Commit después de cada task o grupo lógico completado
- Detener en cualquier checkpoint para validar el story independientemente

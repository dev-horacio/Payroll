# Contract: UI Views

**Framework**: Django 4.2 templates + Bootstrap 5  
**Navigation**: Sidebar persistente en todas las vistas (via `base.html`)

## Sidebar Navigation Items

| Label | URL name | Sección |
|-------|----------|---------|
| Dashboard | `dashboard` | Inicio |
| Empleados | `employees:list` | Gestión |
| Liquidaciones | `liquidations:list` | Gestión |
| Envío de Liquidaciones | `send:index` | Envío |
| Configuración | `settings:index` | Sistema |

---

## Views

### Dashboard (`/`)

**GET** `dashboard`  
Context: `total_empleados_activos`, `liquidaciones_periodo_actual` (Borrador, Enviadas), `periodo_actual`  
Template: `payroll/dashboard.html`

---

### Empleados

#### List (`/empleados/`)
**GET** `employees:list`  
Query params: `?mostrar_eliminados=1`  
Context: `empleados` (QuerySet), `mostrar_eliminados` (bool)  
Template: `payroll/employees/list.html`  
Actions: Nuevo empleado (→ form), Ver detalle, Editar, Eliminar, Reactivar (si eliminado)

#### Detail (`/empleados/<id>/`)
**GET** `employees:detail`  
Context: `empleado`, `liquidaciones` (historial)  
Template: `payroll/employees/detail.html`

#### Create (`/empleados/nuevo/`)
**GET/POST** `employees:create`  
Form: `EmpleadoForm`  
Success → `employees:list`  
Errors → re-render form con mensajes

#### Edit (`/empleados/<id>/editar/`)
**GET/POST** `employees:update`  
Form: `EmpleadoForm` (pre-filled)  
Blocked if: empleado inactivo  
Success → `employees:detail`

#### Delete (`/empleados/<id>/eliminar/`)
**POST** `employees:delete`  
Action: soft delete (activo=False, fecha_eliminacion=now())  
Blocked if: none (soft delete siempre permitido)  
Success → `employees:list`

#### Reactivate (`/empleados/<id>/reactivar/`)
**POST** `employees:reactivate`  
Action: activo=True, fecha_eliminacion=None  
Success → `employees:list`

---

### Liquidaciones

#### List (`/liquidaciones/`)
**GET** `liquidations:list`  
Query params: `?mes=5&anio=2026&estado=B`  
Context: `liquidaciones`, `filtros_form`  
Template: `payroll/liquidations/list.html`

#### Detail (`/liquidaciones/<id>/`)
**GET** `liquidations:detail`  
Context: `liquidacion`, `items`, `email_logs`  
Template: `payroll/liquidations/detail.html`  
Actions: Editar (solo Borrador), Descargar PDF, Enviar email

#### Create (`/liquidaciones/nueva/`)
**GET/POST** `liquidations:create`  
Form: `LiquidacionForm` + `LiquidacionItemFormSet`  
Pre-fill: empleado desde `?empleado_id=X`; días ausencia/licencia/atrasos desde perfil  
On save: recalcular (llama a `calculator.calcular_liquidacion`)  
Blocked if: ya existe liquidación para (empleado, mes, año) → alerta con opción de editar  
Success → `liquidations:detail`

#### Edit (`/liquidaciones/<id>/editar/`)
**GET/POST** `liquidations:update`  
Blocked if: estado == ENVIADA (HTTP 403 con mensaje)  
On save: recalcular  
Success → `liquidations:detail`

#### Download PDF (`/liquidaciones/<id>/pdf/`)
**GET** `liquidations:pdf`  
Response: `FileResponse` con `Content-Disposition: attachment; filename="liquidacion_...pdf"`  
Uses: `document.generar_pdf_liquidacion()`

#### Send Individual (`/liquidaciones/<id>/enviar/`)
**POST** `liquidations:send`  
Action: generar PDF → enviar email → crear EmailLog → marcar Enviada  
Blocked if: empleado sin email → redirect con error message  
Success → `liquidations:detail` con mensaje de éxito

---

### Envío Masivo

#### Index (`/envio/`)
**GET** `send:index`  
Form: selector período (mes/año)  
Template: `payroll/send/index.html`

#### Confirm (`/envio/confirmar/`)
**GET** (con params `?mes=5&anio=2026`)  
Context: `liquidaciones_a_enviar`, `omitidas`, `sin_email`  
Template: `payroll/send/bulk_confirm.html`  
Actions: Confirmar (→ POST `/envio/ejecutar/`), Cancelar

#### Execute (`/envio/ejecutar/`)
**POST** `send:execute`  
Response: redirect → `send:progress` con `envio_id` en sesión

#### Progress (`/envio/progreso/`)
**GET** `send:progress`  
Template: `payroll/send/bulk_progress.html`  
Template polls: SSE endpoint `/envio/stream/`

#### SSE Stream (`/envio/stream/`)
**GET** `send:stream`  
Response: `StreamingHttpResponse(content_type='text/event-stream')`  
Events: `data: {"sent": X, "total": Y, "done": false}` ... `data: {"done": true}`

#### Results (`/envio/resultados/`)
**GET** `send:results`  
Context: `resultados` (lista de EnvioResult), `resumen`  
Template: `payroll/send/bulk_results.html`

---

### Configuración

#### Index (`/configuracion/`)
**GET/POST** `settings:index`  
Forms: `ConfiguracionEmpresaForm`, `ParametrosLegalesForm`, `SMTPForm`, `TramosImpuestoFormSet`  
Template: `payroll/settings/index.html`  
Tabs Bootstrap: Empresa | Parámetros Legales | Email SMTP | Tramos Impuesto

#### UF del Período (`/configuracion/uf/`)
**GET/POST** `settings:periodo_uf`  
Form: `PeriodoUFForm`  
Context: `periodos_uf` (últimos 12)

---

## Authentication

- Todas las vistas requieren `@login_required` (redirect → `/login/`)
- Login: `django.contrib.auth.views.LoginView` con template custom
- Logout: `django.contrib.auth.views.LogoutView` (POST)
- Gestión de admins: via Django Admin (`/admin/auth/user/`)

## Error Handling Pattern

- Validación de formulario: re-render con `form.errors` mostrados via Bootstrap `is-invalid`
- Errores de negocio: `messages.error(request, ...)` → template muestra alert Bootstrap
- Acciones bloqueadas (ENVIADA): HTTP 403 con página de error o redirect con mensaje

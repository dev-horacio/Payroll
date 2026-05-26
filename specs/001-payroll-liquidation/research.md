# Phase 0 Research: App de Liquidación de Sueldos

**Branch**: `001-payroll-liquidation` | **Date**: 2026-05-24

## Technology Stack Decisions

### Decision 1: Web Framework

- **Decision**: Django 4.2 LTS con Django templates
- **Rationale**: Especificado en constitución y confirmado por el usuario. Django 4.2 es una versión LTS con soporte hasta abril 2026 (extended hasta 2027). El ORM cubre todos los modelos necesarios; el sistema de autenticación built-in gestiona los `UsuarioAdmin` sin código adicional; los formularios Django validan RUT y campos numéricos con validadores personalizados.
- **Alternatives considered**: FastAPI + React (descartado: REST API viola constitución principio IV), Flask (descartado: menos batteries-included que Django, requiere más dependencias adicionales)

### Decision 2: Frontend Styling

- **Decision**: Bootstrap 5.3 via CDN
- **Rationale**: Especificado por el usuario. Bootstrap 5 provee sidebar layouts, tablas responsivas, formularios con validación visual y componentes de progreso (barra de progreso para envío masivo) sin JavaScript framework adicional. CDN evita build pipeline.
- **Alternatives considered**: Tailwind CSS (descartado: requiere configuración build), Bootstrap 4 (descartado: versión EOL)

### Decision 3: Base de Datos

- **Decision**: SQLite (desarrollo) / PostgreSQL (producción)
- **Rationale**: Especificado en constitución y confirmado por el usuario. SQLite no requiere servidor para desarrollo local. Django usa el mismo ORM para ambas bases; migración entre engines es transparente. Para ~50 empleados, SQLite es suficiente incluso en producción si se desea simplificar el deploy.
- **Alternatives considered**: MySQL (menos soporte nativo Django para tipos de campo avanzados), MongoDB (no relacional, incompatible con relaciones fuertes del modelo)

### Decision 4: Generación de PDF

- **Decision**: reportlab
- **Rationale**: reportlab genera PDFs programáticamente con control preciso del layout (encabezado empresa, tablas de haberes/descuentos, formato oficial liquidación chilena). Más predecible que weasyprint para layouts de documentos financieros. No requiere browser headless.
- **Alternatives considered**: weasyprint (requiere librerías del sistema más complejas de instalar: pango, cairo; mejor para HTML→PDF pero más pesado), fpdf2 (más simple pero menos maduro), xhtml2pdf (similar a weasyprint)

### Decision 5: Progreso del Envío Masivo en Tiempo Real

- **Decision**: Server-Sent Events (SSE) con Django StreamingHttpResponse
- **Rationale**: FR-013 requiere progreso en tiempo real para envío masivo. SSE es unidireccional (servidor → cliente), sin dependencias adicionales. Django soporta `StreamingHttpResponse` nativo. El cliente recibe eventos `data: {"sent": X, "total": Y}` y actualiza la barra de progreso Bootstrap.
- **Alternatives considered**: WebSockets (requiere django-channels + Redis, exceso para progreso unidireccional), polling AJAX (más simple pero menos eficiente; aceptable como fallback), Celery (requiere broker externo, viola YAGNI para este scope)

### Decision 6: Validación RUT Chileno

- **Decision**: Validador personalizado Django (`validators.py`) con algoritmo módulo 11
- **Rationale**: El RUT chileno usa algoritmo dígito verificador módulo 11 estándar. Se implementa como `django.core.validators.RegexValidator` + validador custom. Cero dependencias externas. Reutilizable en formularios y models.
- **Alternatives considered**: librería `rut-chile` (PyPI, 3rd party — viola constitución "No agregar dependencias externas sin justificación explícita")

### Decision 7: Autenticación

- **Decision**: `django.contrib.auth` con modelo `User` estándar + validadores de contraseña custom
- **Rationale**: Django Auth provee login/logout, sesiones, CSRF protection y decoradores `@login_required`. Los `UsuarioAdmin` son `User` de Django (is_staff=True). El validador de contraseña (mínimo 8 chars, al menos una letra y un número) se implementa como `AUTH_PASSWORD_VALIDATORS` custom en settings.
- **Alternatives considered**: django-allauth (innecesario para login simple interno), JWT (sin REST API no aplica)

### Decision 8: Tabla Impuesto a la Renta

- **Decision**: Modelo `TramosImpuesto` en base de datos, editable desde Configuración
- **Rationale**: La tabla de tramos UTM del SII cambia anualmente. Almacenarla en DB permite actualizarla desde la UI (FR-017) sin modificar código. Estructura: `[{desde_utm, hasta_utm, factor, descuento_utm}]`.
- **Alternatives considered**: Hardcoded en settings.py (requiere redeploy para actualizar), archivo JSON (menos accesible para administradores no técnicos)

### Decision 9: Configuración por Variables de Entorno

- **Decision**: `django-environ` (`.env` file)
- **Rationale**: Especificado en constitución. Gestiona DATABASE_URL, SECRET_KEY, EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_TLS, SESSION_COOKIE_AGE.
- **Alternatives considered**: python-decouple (similar funcionalidad, menor adopción)

## Chilean Payroll Calculation Research

### Cálculo AFP
- Base legal: DL 3.500 (AFP obligatoria)
- Tasa: 10% + comisión variable por AFP (promedio ~1.3%, rango 0.58%–1.45% según AFP)
- Base: base imponible afecta (tope 90 UF)
- Comisión AFP almacenada en perfil empleado (por empleado)

### Cálculo ISAPRE / Fonasa
- Base legal: Ley 18.469 (Fonasa), Ley 18.933 (ISAPRE)
- Tasa ISAPRE/Fonasa: 7% de base afecta
- Adicional ISAPRE: (plan_uf × valor_uf) − 7%_base_afecta; si > 0 y empleado tiene plan ISAPRE
- Tope base: 90 UF × valor UF período
- Empleados Fonasa: solo pagan el 7%, sin adicional

### Cálculo Seguro Cesantía
- Base legal: Ley 19.728
- Tasa trabajador: 0.6% sobre base imponible completa (sin tope 90 UF para cesantía)
- Nota: el tope de 90 UF aplica solo para AFP e ISAPRE; cesantía usa base imponible completa

### Gratificación Legal
- Base legal: Art. 50 Código del Trabajo
- Método: 25% del sueldo base ajustado, tope 4.75 × IMM mensual vigente
- Se incluye en base imponible
- Calculada automáticamente; no ingresada manualmente

### Impuesto Segunda Categoría
- Base legal: Art. 43 Ley de Impuesto a la Renta
- Tabla tramos en UTM; progresiva
- Base: base imponible completa (no se aplica tope 90 UF para impuesto renta)
- Exento si base < 13.5 UTM (aprox.)
- El sistema mantiene la tabla actualizable desde Configuración

### Tope Imponible
- 90 UF mensuales (tope para AFP e ISAPRE únicamente)
- Conversión: tope_pesos = 90 × valor_uf_periodo
- base_afecta = min(base_imponible, tope_pesos)

### Descuento Proporcional por Ausencias
- Fórmula: sueldo_ajustado = sueldo_base × (días_trabajados − días_ausencia − días_licencia) / días_trabajados_contractuales
- Horas atrasos: descuento_atrasos = (sueldo_base / (días_trabajados × 8)) × horas_atrasos
- Se aplica antes de cualquier cálculo de imposiciones

## Resolved NEEDS CLARIFICATION Items

Todos los items estaban resueltos desde las sesiones de clarificación. No hay NEEDS CLARIFICATION pendientes al inicio de planificación.

## Dependencies Summary

```
django==4.2.*
reportlab>=4.0
django-environ>=0.11
pytest-django>=4.7
pytest>=7.4
bootstrap5 (via CDN — no pip package)
```

Nota: Bootstrap vía CDN; no requiere npm ni build pipeline.

# Contract: Mailer Service

**File**: `payroll/services/mailer.py`  
**Type**: Module with injectable email backend (mockeable para tests)

## Interface

```python
def enviar_liquidacion(
    pdf_bytes: bytes,
    filename: str,
    email_destino: str,
    nombre_empleado: str,
    periodo_label: str,
    connection=None,        # inyectable para tests (EmailBackend mock)
) -> EnvioResult:
    ...


def enviar_liquidaciones_bulk(
    envios: list[BulkEnvioItem],
    progress_callback: Callable[[int, int], None] | None = None,
    connection=None,
) -> list[EnvioResult]:
    """
    progress_callback(sent, total) llamado tras cada envío exitoso o fallido.
    Usado por la vista SSE para reportar progreso en tiempo real.
    """
    ...
```

## Types

```python
@dataclass
class BulkEnvioItem:
    liquidacion_id: int
    pdf_bytes: bytes
    filename: str
    email_destino: str
    nombre_empleado: str
    periodo_label: str


@dataclass
class EnvioResult:
    liquidacion_id: int
    exitoso: bool
    motivo_falla: str   # "" si exitoso
    email_destino: str
```

## Guarantees

- No conoce la lógica de cálculo ni accede a modelos Django directamente
- Recibe `pdf_bytes` ya generados; no llama a `document.py`
- Usa `django.core.mail.EmailMessage` con el backend configurado en `settings.EMAIL_BACKEND`
- Errores de SMTP se capturan y devuelven en `EnvioResult.motivo_falla` (nunca silenciados)
- Lanza `ValueError` si `email_destino` está vacío (validación de precondición)
- `connection=None` → usa el backend real; `connection=mock` → testeable sin SMTP

## Email Format

```
Subject: Liquidación de Sueldo - {nombre_empleado} - {periodo_label}
From: settings.DEFAULT_FROM_EMAIL
To: {email_destino}
Body: "Estimado/a {nombre_empleado}, adjunto encontrará su liquidación de sueldo correspondiente al período {periodo_label}."
Attachment: {filename} (application/pdf)
```

## Configuration (via django-environ / settings.py)

```python
EMAIL_BACKEND    = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST       = env('EMAIL_HOST')
EMAIL_PORT       = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER  = env('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS    = env.bool('EMAIL_USE_TLS', default=True)
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL')
```

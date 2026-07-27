"""
Email dispatch service — no DB access, no side effects beyond sending email.
Uses injectable connection for testability (pass locmem backend in tests).
"""
from dataclasses import dataclass, field
from typing import Callable, Optional

from django.conf import settings
from django.core.mail import EmailMessage, get_connection, send_mail


@dataclass
class EnvioResult:
    liquidacion_id: int
    exitoso: bool
    motivo_falla: str
    email_destino: str


@dataclass
class BulkEnvioItem:
    liquidacion_id: int
    pdf_bytes: bytes
    filename: str
    email_destino: str
    nombre_empleado: str
    periodo_label: str


def enviar_liquidacion(
    pdf_bytes: bytes,
    filename: str,
    email_destino: str,
    nombre_empleado: str,
    periodo_label: str,
    liquidacion_id: int = 0,
    connection=None,
) -> EnvioResult:
    """
    Send a single liquidación PDF via email.

    Raises ValueError if email_destino is empty.
    Returns EnvioResult with exitoso=False on SMTP errors (never re-raises).
    """
    if not email_destino or not email_destino.strip():
        raise ValueError("email_destino no puede estar vacío")

    nombre_empleado_split = nombre_empleado.strip().split()
    subject = f"Liquidación de Sueldo - {periodo_label}"
    body = (
        f"Estimado/a {nombre_empleado_split[0]},\n\n"
        f"Adjunto encontrará su liquidación de sueldo correspondiente al período {periodo_label}.\n\n"
        "Saludos,\nDepartamento de Recursos Humanos"
    )

    try:
        msg = EmailMessage(
            subject=subject,
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[email_destino],
            connection=connection,
        )
        msg.attach(filename, pdf_bytes, 'application/pdf')
        msg.send()
        print(f"Email enviado exitosamente a {email_destino} para liquidación ID {liquidacion_id}")
        return EnvioResult(
            liquidacion_id=liquidacion_id,
            exitoso=True,
            motivo_falla='',
            email_destino=email_destino,
        )
    except Exception as exc:
        return EnvioResult(
            liquidacion_id=liquidacion_id,
            exitoso=False,
            motivo_falla=str(exc),
            email_destino=email_destino,
        )


def enviar_liquidaciones_bulk(
    envios: list,  # list[BulkEnvioItem]
    progress_callback: Optional[Callable[[int, int], None]] = None,
    connection=None,
) -> list:  # list[EnvioResult]
    """
    Send multiple liquidaciones in sequence.
    Calls progress_callback(sent_so_far, total) after each attempt.
    A shared connection is opened once and reused for all messages.
    """
    if not envios:
        return []

    total = len(envios)
    results = []

    conn = connection or get_connection()
    try:
        conn.open()
        for i, item in enumerate(envios, start=1):
            result = enviar_liquidacion(
                pdf_bytes=item.pdf_bytes,
                filename=item.filename,
                email_destino=item.email_destino,
                nombre_empleado=item.nombre_empleado,
                periodo_label=item.periodo_label,
                liquidacion_id=item.liquidacion_id,
                connection=conn,
            )
            results.append(result)
            if progress_callback:
                progress_callback(i, total)
    finally:
        conn.close()

    return results

"""
Unit tests for payroll/services/mailer.py — Constitution Principle V.
Uses django.core.mail.backends.locmem.EmailBackend to avoid real SMTP.
No database access; purely functional tests.
"""
import pytest
from django.core import mail
from django.core.mail import get_connection

from payroll.services.mailer import (
    BulkEnvioItem,
    EnvioResult,
    enviar_liquidacion,
    enviar_liquidaciones_bulk,
)

PDF_STUB = b'%PDF-1.4 stub content'
FILENAME = 'liquidacion_12345678_202605.pdf'


def _locmem():
    """Return a locmem email connection that stores messages in django.core.mail.outbox."""
    return get_connection('django.core.mail.backends.locmem.EmailBackend')


# ── enviar_liquidacion ────────────────────────────────────────────────────────

class TestEnviarLiquidacion:
    def test_successful_send_returns_exitoso_true(self):
        result = enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='empleado@test.cl',
            nombre_empleado='Juan Pérez',
            periodo_label='Mayo 2026',
            liquidacion_id=1,
            connection=_locmem(),
        )
        assert result.exitoso is True
        assert result.motivo_falla == ''
        assert result.email_destino == 'empleado@test.cl'
        assert result.liquidacion_id == 1

    def test_email_is_placed_in_outbox(self):
        mail.outbox = []
        enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='empleado@test.cl',
            nombre_empleado='Juan Pérez',
            periodo_label='Mayo 2026',
            connection=_locmem(),
        )
        assert len(mail.outbox) == 1

    def test_email_subject_contains_name_and_period(self):
        mail.outbox = []
        enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='x@x.cl',
            nombre_empleado='Ana López',
            periodo_label='Junio 2026',
            connection=_locmem(),
        )
        subject = mail.outbox[0].subject
        assert 'Ana López' in subject
        assert 'Junio 2026' in subject

    def test_email_has_pdf_attachment(self):
        mail.outbox = []
        enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='x@x.cl',
            nombre_empleado='Test',
            periodo_label='Mayo 2026',
            connection=_locmem(),
        )
        msg = mail.outbox[0]
        assert len(msg.attachments) == 1
        attach_name, attach_data, attach_mime = msg.attachments[0]
        assert attach_name == FILENAME
        assert attach_data == PDF_STUB
        assert attach_mime == 'application/pdf'

    def test_email_recipient_is_correct(self):
        mail.outbox = []
        enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='destino@empresa.cl',
            nombre_empleado='Test',
            periodo_label='Mayo 2026',
            connection=_locmem(),
        )
        assert 'destino@empresa.cl' in mail.outbox[0].to

    def test_empty_email_raises_value_error(self):
        with pytest.raises(ValueError, match='email_destino'):
            enviar_liquidacion(
                pdf_bytes=PDF_STUB,
                filename=FILENAME,
                email_destino='',
                nombre_empleado='Test',
                periodo_label='Mayo 2026',
                connection=_locmem(),
            )

    def test_whitespace_only_email_raises_value_error(self):
        with pytest.raises(ValueError, match='email_destino'):
            enviar_liquidacion(
                pdf_bytes=PDF_STUB,
                filename=FILENAME,
                email_destino='   ',
                nombre_empleado='Test',
                periodo_label='Mayo 2026',
                connection=_locmem(),
            )

    def test_smtp_error_returns_exitoso_false(self):
        """Simulate SMTP failure by using a connection that raises on send."""

        class FailingConnection:
            def send_messages(self, messages):
                raise ConnectionRefusedError("SMTP server refused connection")

            def open(self):
                pass

            def close(self):
                pass

        result = enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='x@x.cl',
            nombre_empleado='Test',
            periodo_label='Mayo 2026',
            connection=FailingConnection(),
        )
        assert result.exitoso is False
        assert result.motivo_falla != ''

    def test_failure_does_not_raise_exception(self):
        """SMTP errors must be swallowed and reported in result, not raised."""
        class AlwaysFailConnection:
            def send_messages(self, messages):
                raise Exception("Unexpected SMTP error")

            def open(self):
                pass

            def close(self):
                pass

        result = enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='x@x.cl',
            nombre_empleado='Test',
            periodo_label='Mayo 2026',
            connection=AlwaysFailConnection(),
        )
        assert result.exitoso is False

    def test_liquidacion_id_echoed_in_result(self):
        result = enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='x@x.cl',
            nombre_empleado='Test',
            periodo_label='Mayo 2026',
            liquidacion_id=42,
            connection=_locmem(),
        )
        assert result.liquidacion_id == 42

    def test_default_liquidacion_id_is_zero(self):
        result = enviar_liquidacion(
            pdf_bytes=PDF_STUB,
            filename=FILENAME,
            email_destino='x@x.cl',
            nombre_empleado='Test',
            periodo_label='Mayo 2026',
            connection=_locmem(),
        )
        assert result.liquidacion_id == 0


# ── enviar_liquidaciones_bulk ─────────────────────────────────────────────────

class TestEnviarLiquidacionesBulk:
    def _make_item(self, n: int) -> BulkEnvioItem:
        return BulkEnvioItem(
            liquidacion_id=n,
            pdf_bytes=PDF_STUB,
            filename=f'liquidacion_{n:03d}_202605.pdf',
            email_destino=f'emp{n}@test.cl',
            nombre_empleado=f'Empleado {n}',
            periodo_label='Mayo 2026',
        )

    def test_empty_list_returns_empty(self):
        results = enviar_liquidaciones_bulk([], connection=_locmem())
        assert results == []

    def test_sends_all_emails(self):
        mail.outbox = []
        items = [self._make_item(i) for i in range(1, 4)]
        results = enviar_liquidaciones_bulk(items, connection=_locmem())
        assert len(results) == 3
        assert all(r.exitoso for r in results)
        assert len(mail.outbox) == 3

    def test_progress_callback_called_once_per_item(self):
        items = [self._make_item(i) for i in range(1, 4)]
        calls = []
        enviar_liquidaciones_bulk(
            items,
            progress_callback=lambda sent, total: calls.append((sent, total)),
            connection=_locmem(),
        )
        assert calls == [(1, 3), (2, 3), (3, 3)]

    def test_results_carry_liquidacion_ids(self):
        items = [self._make_item(i) for i in [10, 20, 30]]
        results = enviar_liquidaciones_bulk(items, connection=_locmem())
        ids = [r.liquidacion_id for r in results]
        assert ids == [10, 20, 30]

    def test_failed_item_continues_bulk(self):
        """Bulk send must not abort when one item fails."""
        fail_item = BulkEnvioItem(
            liquidacion_id=1,
            pdf_bytes=PDF_STUB,
            filename='fail.pdf',
            email_destino='good@test.cl',
            nombre_empleado='Good',
            periodo_label='Mayo 2026',
        )
        good_item = self._make_item(2)
        items = [fail_item, good_item]

        class MixedConnection:
            """Fails on first message, succeeds on rest."""
            _count = 0

            def send_messages(self, messages):
                self._count += 1
                if self._count == 1:
                    raise ConnectionRefusedError("Failed")
                return 1

            def open(self):
                pass

            def close(self):
                pass

        results = enviar_liquidaciones_bulk(items, connection=MixedConnection())
        assert len(results) == 2
        assert results[0].exitoso is False
        assert results[1].exitoso is True

"""
Unit tests for payroll/services/document.py — Constitution Principle V.
Verifies PDF generation produces valid content with correct values.
No database access; purely functional tests.
"""
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
import pytest
import reportlab.rl_config

from payroll.services.document import (
    DocumentInput,
    DocumentGenerationError,
    generar_pdf_liquidacion,
)


@contextmanager
def _uncompressed_pdf():
    """Temporarily disable PDF page compression so content is readable in raw bytes."""
    original = reportlab.rl_config.pageCompression
    reportlab.rl_config.pageCompression = 0
    try:
        yield
    finally:
        reportlab.rl_config.pageCompression = original


def _pdf_text(data: DocumentInput) -> str:
    """Generate PDF with compression off and return content as latin-1 string."""
    with _uncompressed_pdf():
        pdf = generar_pdf_liquidacion(data)
    return pdf.decode('latin-1', errors='replace')


# ── Fixture ──────────────────────────────────────────────────────────────────

def base_input(**overrides) -> DocumentInput:
    defaults = dict(
        razon_social='Empresa Demo SpA',
        rut_empresa='76.123.456-7',
        direccion='Av. Providencia 1234, Santiago',
        giro='Servicios de Tecnología',
        telefono='+56 2 2345 6789',
        nombre_completo='Juan Andrés Pérez González',
        rut='15.678.901-2',
        cargo='Desarrollador Senior',
        fecha_ingreso=date(2021, 3, 15),
        jornada='FULL',
        nombre_afp='Habitat',
        forma_pago='DEPOSITO',
        mes=5,
        anio=2026,
        valor_uf=Decimal('38500'),
        dias_trabajados=30,
        dias_ausencia=0,
        dias_licencia=0,
        horas_atrasos=Decimal('0'),
        sueldo_base=Decimal('800000'),
        sueldo_base_ajustado=Decimal('800000'),
        gratificacion_legal=Decimal('200000'),
        aguinaldo=Decimal('0'),
        bono=Decimal('0'),
        colacion=Decimal('0'),
        movilizacion=Decimal('0'),
        otros_no_imponibles=[],
        base_imponible=Decimal('1000000'),
        tope_imponible_pesos=Decimal('3465000'),
        base_afecta=Decimal('1000000'),
        descuento_afp=Decimal('112700'),
        comision_afp=Decimal('0.0127'),
        descuento_fondo_salud=Decimal('70000'),
        descuento_adicional_isapre=Decimal('0'),
        descuento_cesantia=Decimal('6000'),
        descuento_impuesto_renta=Decimal('0'),
        anticipo=Decimal('0'),
        otros_descuentos=[],
        total_bruto=Decimal('1000000'),
        sueldo_liquido=Decimal('811300'),
    )
    defaults.update(overrides)
    return DocumentInput(**defaults)


# ── Basic output ─────────────────────────────────────────────────────────────

class TestPDFOutput:
    def test_returns_bytes(self):
        pdf = generar_pdf_liquidacion(base_input())
        assert isinstance(pdf, bytes)

    def test_pdf_starts_with_header(self):
        pdf = generar_pdf_liquidacion(base_input())
        assert pdf[:4] == b'%PDF'

    def test_pdf_not_empty(self):
        pdf = generar_pdf_liquidacion(base_input())
        assert len(pdf) > 1000  # realistic minimum size

    def test_same_input_same_output_length(self):
        inp = base_input()
        pdf1 = generar_pdf_liquidacion(inp)
        pdf2 = generar_pdf_liquidacion(inp)
        # Reportlab may embed timestamps; check structure is equivalent
        assert len(pdf1) == len(pdf2)


# ── Content verification ──────────────────────────────────────────────────────

class TestPDFContent:
    """Content tests use uncompressed mode so text is readable in raw bytes."""

    def test_contains_employee_name(self):
        assert 'Juan' in _pdf_text(base_input())

    def test_contains_company_name(self):
        assert 'Empresa Demo' in _pdf_text(base_input())

    def test_contains_period_year(self):
        assert '2026' in _pdf_text(base_input(mes=5, anio=2026))

    def test_contains_rut(self):
        content = _pdf_text(base_input())
        assert '15.678.901-2' in content or '15678901' in content

    def test_contains_afp_name(self):
        assert 'Habitat' in _pdf_text(base_input())

    def test_contains_liquido_label(self):
        content = _pdf_text(base_input())
        assert 'SUELDO' in content and 'PAGAR' in content


# ── Edge cases ────────────────────────────────────────────────────────────────

class TestPDFEdgeCases:
    def test_with_isapre_additional(self):
        content = _pdf_text(base_input(
            descuento_adicional_isapre=Decimal('50000'),
            nombre_afp='Cuprum',
        ))
        assert 'ISAPRE' in content or 'isapre' in content.lower()

    def test_with_otros_no_imponibles(self):
        pdf = generar_pdf_liquidacion(base_input(
            otros_no_imponibles=[('Bono educación', Decimal('30000'))],
            total_bruto=Decimal('1030000'),
        ))
        assert isinstance(pdf, bytes) and len(pdf) > 1000

    def test_with_anticipo(self):
        pdf = generar_pdf_liquidacion(base_input(
            anticipo=Decimal('100000'),
            sueldo_liquido=Decimal('711300'),
        ))
        assert isinstance(pdf, bytes)

    def test_with_ausencias(self):
        pdf = generar_pdf_liquidacion(base_input(
            sueldo_base=Decimal('800000'),
            sueldo_base_ajustado=Decimal('746667'),
            dias_ausencia=2,
        ))
        assert isinstance(pdf, bytes)

    def test_fonasa_employee(self):
        pdf = generar_pdf_liquidacion(base_input(
            descuento_adicional_isapre=Decimal('0'),
        ))
        assert isinstance(pdf, bytes)

    def test_forma_pago_cheque(self):
        assert 'Cheque' in _pdf_text(base_input(forma_pago='CHEQUE'))

    def test_part_time_jornada(self):
        assert 'Part-time' in _pdf_text(base_input(jornada='PART'))

    def test_high_salary_tope_reached(self):
        pdf = generar_pdf_liquidacion(base_input(
            sueldo_base=Decimal('5000000'),
            sueldo_base_ajustado=Decimal('5000000'),
            base_imponible=Decimal('6250000'),
            base_afecta=Decimal('3465000'),
            total_bruto=Decimal('6250000'),
            sueldo_liquido=Decimal('4500000'),
        ))
        assert isinstance(pdf, bytes)


# ── Error handling ────────────────────────────────────────────────────────────

class TestDocumentGenerationError:
    def test_invalid_input_raises_error(self):
        with pytest.raises(DocumentGenerationError):
            # Pass a completely broken input to trigger an error
            generar_pdf_liquidacion(None)  # type: ignore

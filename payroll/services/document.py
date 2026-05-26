"""
Pure PDF generation service — no DB access, no side effects.
Given the same input always produces equivalent PDF content.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, HRFlowable,
)


class DocumentGenerationError(Exception):
    pass


_MESES = [
    '', 'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
    'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
]

_GRAY = colors.HexColor('#6c757d')
_LIGHT_GRAY = colors.HexColor('#f8f9fa')
_DARK = colors.HexColor('#212529')
_PRIMARY = colors.HexColor('#0d6efd')
_SUCCESS = colors.HexColor('#198754')


@dataclass
class DocumentInput:
    # Empresa
    razon_social: str
    rut_empresa: str
    direccion: str
    giro: str
    telefono: str

    # Empleado
    nombre_completo: str
    rut: str
    cargo: str
    fecha_ingreso: date
    jornada: str
    nombre_afp: str
    forma_pago: str

    # Período
    mes: int
    anio: int
    valor_uf: Decimal

    # Asistencia
    dias_trabajados: int
    dias_ausencia: int
    dias_licencia: int
    horas_atrasos: Decimal

    # Haberes imponibles
    sueldo_base: Decimal
    sueldo_base_ajustado: Decimal
    gratificacion_legal: Decimal
    aguinaldo: Decimal
    bono: Decimal

    # Haberes no imponibles
    colacion: Decimal
    movilizacion: Decimal
    otros_no_imponibles: list = field(default_factory=list)  # list[tuple[str, Decimal]]

    # Bases y topes
    base_imponible: Decimal = Decimal('0')
    tope_imponible_pesos: Decimal = Decimal('0')
    base_afecta: Decimal = Decimal('0')

    # Descuentos legales
    descuento_afp: Decimal = Decimal('0')
    comision_afp: Decimal = Decimal('0')
    descuento_fondo_salud: Decimal = Decimal('0')
    descuento_adicional_isapre: Decimal = Decimal('0')
    descuento_cesantia: Decimal = Decimal('0')
    descuento_impuesto_renta: Decimal = Decimal('0')

    # Descuentos adicionales
    anticipo: Decimal = Decimal('0')
    otros_descuentos: list = field(default_factory=list)  # list[tuple[str, Decimal]]

    # Totales
    total_bruto: Decimal = Decimal('0')
    sueldo_liquido: Decimal = Decimal('0')


def _fmt(value: Decimal) -> str:
    """Format a Decimal as a peso amount with thousands separator."""
    try:
        n = int(round(value))
        return f"${n:,.0f}".replace(',', '.')
    except (TypeError, ValueError):
        return '$0'


def _pct(value: Decimal) -> str:
    """Format comision_afp stored as fraction (0.0127) → '1.27%'."""
    try:
        return f"{float(value) * 100:.2f}%"
    except (TypeError, ValueError):
        return '0%'


def generar_pdf_liquidacion(data: DocumentInput) -> bytes:
    """
    Generate a PDF liquidación for a Chilean employee.
    Returns raw PDF bytes. Raises DocumentGenerationError on failure.
    """
    try:
        return _build_pdf(data)
    except Exception as exc:
        raise DocumentGenerationError(f"Error generando PDF: {exc}") from exc


def _build_pdf(data: DocumentInput) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    styles = getSampleStyleSheet()
    normal = styles['Normal']
    normal.fontSize = 8
    normal.leading = 11

    h1 = ParagraphStyle('h1', fontSize=13, fontName='Helvetica-Bold', textColor=_DARK, spaceAfter=2)
    h2 = ParagraphStyle('h2', fontSize=9, fontName='Helvetica-Bold', textColor=_PRIMARY, spaceAfter=4)
    small = ParagraphStyle('small', fontSize=7, textColor=_GRAY, leading=10)
    bold8 = ParagraphStyle('bold8', fontSize=8, fontName='Helvetica-Bold')
    right8 = ParagraphStyle('right8', fontSize=8, alignment=2)  # TA_RIGHT
    rightbold = ParagraphStyle('rightbold', fontSize=8, fontName='Helvetica-Bold', alignment=2)

    story = []

    # ── Encabezado empresa ───────────────────────────────────────────────────
    empresa_data = [
        [Paragraph(data.razon_social, h1), Paragraph('LIQUIDACIÓN DE SUELDO', h1)],
        [
            Paragraph(f"RUT: {data.rut_empresa} · Giro: {data.giro}", small),
            Paragraph(f"{_MESES[data.mes]} {data.anio}", ParagraphStyle('period', fontSize=11, fontName='Helvetica-Bold', alignment=2, textColor=_PRIMARY)),
        ],
        [
            Paragraph(f"{data.direccion}{' · Tel: ' + data.telefono if data.telefono else ''}", small),
            '',
        ],
    ]
    empresa_tbl = Table(empresa_data, colWidths=[10 * cm, 7.2 * cm])
    empresa_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story.append(empresa_tbl)
    story.append(HRFlowable(width='100%', thickness=1.5, color=_PRIMARY, spaceAfter=6))

    # ── Datos empleado ───────────────────────────────────────────────────────
    story.append(Paragraph('DATOS DEL TRABAJADOR', h2))

    ingreso_str = data.fecha_ingreso.strftime('%d/%m/%Y') if data.fecha_ingreso else '—'
    jornada_str = 'Full-time' if data.jornada == 'FULL' else 'Part-time'
    forma_pago_map = {'DEPOSITO': 'Depósito bancario', 'CHEQUE': 'Cheque', 'EFECTIVO': 'Efectivo'}
    forma_pago_str = forma_pago_map.get(data.forma_pago, data.forma_pago)

    emp_data = [
        [Paragraph('Nombre:', bold8), Paragraph(data.nombre_completo, normal),
         Paragraph('RUT:', bold8), Paragraph(data.rut, normal)],
        [Paragraph('Cargo:', bold8), Paragraph(data.cargo, normal),
         Paragraph('Ingreso:', bold8), Paragraph(ingreso_str, normal)],
        [Paragraph('AFP:', bold8), Paragraph(data.nombre_afp, normal),
         Paragraph('Jornada:', bold8), Paragraph(jornada_str, normal)],
        [Paragraph('Forma de Pago:', bold8), Paragraph(forma_pago_str, normal),
         Paragraph('UF Período:', bold8), Paragraph(f"${float(data.valor_uf):,.2f}", normal)],
    ]
    emp_tbl = Table(emp_data, colWidths=[2.8 * cm, 5.6 * cm, 2.8 * cm, 6 * cm])
    emp_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), _LIGHT_GRAY),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [_LIGHT_GRAY, colors.white]),
        ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#dee2e6')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(emp_tbl)

    # Asistencia
    story.append(Spacer(1, 6))
    story.append(Paragraph('ASISTENCIA DEL PERÍODO', h2))
    asis_data = [
        ['Días contractuales', 'Ausencias', 'Licencias médicas', 'Horas atrasos'],
        [str(data.dias_trabajados), str(data.dias_ausencia), str(data.dias_licencia), str(data.horas_atrasos)],
    ]
    asis_tbl = Table(asis_data, colWidths=[4.3 * cm] * 4)
    asis_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), _PRIMARY),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#dee2e6')),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(asis_tbl)

    # ── Tabla haberes ────────────────────────────────────────────────────────
    story.append(Spacer(1, 8))
    story.append(Paragraph('HABERES', h2))

    def _hab_row(concepto, imponible=None, no_imponible=None):
        return [
            Paragraph(concepto, normal),
            Paragraph(_fmt(imponible) if imponible else '—', right8),
            Paragraph(_fmt(no_imponible) if no_imponible else '—', right8),
        ]

    ZERO = Decimal('0')
    hab_rows = [
        [Paragraph('Concepto', bold8),
         Paragraph('Imponible', ParagraphStyle('ch', fontSize=8, fontName='Helvetica-Bold', alignment=2)),
         Paragraph('No Imponible', ParagraphStyle('ch', fontSize=8, fontName='Helvetica-Bold', alignment=2))],
    ]

    # Sueldo base + ajuste
    if data.sueldo_base_ajustado != data.sueldo_base:
        hab_rows.append(_hab_row(f"Sueldo Base (${int(data.sueldo_base):,})", None, None))
        hab_rows.append(_hab_row('Sueldo Base Ajustado (ausencias/atrasos)', data.sueldo_base_ajustado))
    else:
        hab_rows.append(_hab_row('Sueldo Base', data.sueldo_base))

    hab_rows.append(_hab_row('Gratificación Legal', data.gratificacion_legal))

    if data.aguinaldo and data.aguinaldo > ZERO:
        hab_rows.append(_hab_row('Aguinaldo', data.aguinaldo))
    if data.bono and data.bono > ZERO:
        hab_rows.append(_hab_row('Bono', data.bono))
    if data.colacion and data.colacion > ZERO:
        hab_rows.append(_hab_row('Colación', None, data.colacion))
    if data.movilizacion and data.movilizacion > ZERO:
        hab_rows.append(_hab_row('Movilización', None, data.movilizacion))
    for concepto, monto in (data.otros_no_imponibles or []):
        if monto > ZERO:
            hab_rows.append(_hab_row(concepto, None, monto))

    # Totals row
    total_imponible = data.base_imponible
    total_no_imp = data.total_bruto - data.base_imponible if data.total_bruto > data.base_imponible else ZERO
    hab_rows.append([
        Paragraph('TOTAL BRUTO', bold8),
        Paragraph(_fmt(total_imponible), rightbold),
        Paragraph(_fmt(total_no_imp) if total_no_imp > ZERO else '—', rightbold),
    ])

    hab_tbl = Table(hab_rows, colWidths=[9.6 * cm, 3.8 * cm, 3.8 * cm])
    hab_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#495057')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, _LIGHT_GRAY]),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e9ecef')),
        ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#dee2e6')),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(hab_tbl)

    # ── Tabla descuentos ─────────────────────────────────────────────────────
    story.append(Spacer(1, 8))
    story.append(Paragraph('DESCUENTOS', h2))

    def _desc_row(concepto, monto):
        return [Paragraph(concepto, normal), Paragraph(_fmt(monto), right8)]

    afp_label = f"AFP {data.nombre_afp} (10% + comisión {_pct(data.comision_afp)})"
    desc_rows = [
        [Paragraph('Concepto', bold8),
         Paragraph('Monto', ParagraphStyle('ch2', fontSize=8, fontName='Helvetica-Bold', alignment=2))],
        _desc_row(afp_label, data.descuento_afp),
        _desc_row('Fondo de Salud FONASA/ISAPRE (7%)', data.descuento_fondo_salud),
    ]

    if data.descuento_adicional_isapre and data.descuento_adicional_isapre > ZERO:
        desc_rows.append(_desc_row('Adicional ISAPRE', data.descuento_adicional_isapre))

    if data.descuento_cesantia and data.descuento_cesantia > ZERO:
        desc_rows.append(_desc_row('Seguro de Cesantía (0.6%)', data.descuento_cesantia))

    if data.descuento_impuesto_renta and data.descuento_impuesto_renta > ZERO:
        desc_rows.append(_desc_row('Impuesto Único Segunda Categoría', data.descuento_impuesto_renta))

    if data.anticipo and data.anticipo > ZERO:
        desc_rows.append(_desc_row('Anticipo', data.anticipo))

    for concepto, monto in (data.otros_descuentos or []):
        if monto > ZERO:
            desc_rows.append(_desc_row(concepto, monto))

    total_desc = (
        data.descuento_afp + data.descuento_fondo_salud + data.descuento_adicional_isapre
        + data.descuento_cesantia + data.descuento_impuesto_renta + data.anticipo
        + sum(m for _, m in (data.otros_descuentos or []) if m > ZERO)
    )
    desc_rows.append([
        Paragraph('TOTAL DESCUENTOS', bold8),
        Paragraph(_fmt(total_desc), rightbold),
    ])

    desc_tbl = Table(desc_rows, colWidths=[13.4 * cm, 3.8 * cm])
    desc_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#495057')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, _LIGHT_GRAY]),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e9ecef')),
        ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#dee2e6')),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(desc_tbl)

    # ── Pie: sueldo líquido ──────────────────────────────────────────────────
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width='100%', thickness=2, color=_SUCCESS, spaceAfter=6))

    liquido_data = [[
        Paragraph('SUELDO LÍQUIDO A PAGAR', ParagraphStyle(
            'liq_label', fontSize=12, fontName='Helvetica-Bold', textColor=_DARK
        )),
        Paragraph(_fmt(data.sueldo_liquido), ParagraphStyle(
            'liq_val', fontSize=14, fontName='Helvetica-Bold', textColor=_SUCCESS, alignment=2
        )),
    ]]
    liq_tbl = Table(liquido_data, colWidths=[10 * cm, 7.2 * cm])
    liq_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#d1e7dd')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('ROUNDEDCORNERS', [4, 4, 4, 4]),
    ]))
    story.append(liq_tbl)

    doc.build(story)
    return buf.getvalue()

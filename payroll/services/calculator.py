"""
Pure calculation module — no DB access, no side effects.
Given the same input always produces the same output.
"""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional


def _d(value) -> Decimal:
    return Decimal(str(value))


def _round(value: Decimal) -> Decimal:
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


@dataclass
class TramoImpuesto:
    desde_clp: Decimal
    hasta_clp: Optional[Decimal]
    factor: Decimal
    cantidad_a_rebajar: Decimal


@dataclass
class CalculatorInput:
    # Haberes imponibles ingresados
    sueldo_base: Decimal
    otros_haberes: list = field(default_factory=list)  # list[tuple[str, Decimal]]

    # Haberes no imponibles ingresados
    otros_no_imponibles: list = field(default_factory=list)  # list[tuple[str, Decimal]]

    # Descuentos adicionales ingresados
    otros_descuentos: list = field(default_factory=list)  # list[tuple[str, Decimal]]

    # Asistencia del período
    dias_trabajados: int = 30
    dias_ausencia: int = 0
    dias_licencia: int = 0
    horas_atrasos: Decimal = field(default_factory=lambda: Decimal('0'))

    # Datos AFP (del perfil del empleado)
    comision_afp: Decimal = field(default_factory=lambda: Decimal('0'))
    afecto_seguro_cesantia: bool = True

    # Datos salud (del perfil del empleado; 0 = Fonasa)
    valor_plan_isapre_uf: Decimal = field(default_factory=lambda: Decimal('0'))

    # Valor UF del período
    valor_uf: Decimal = field(default_factory=lambda: Decimal('0'))

    # Parámetros legales
    imm_mensual: Decimal = field(default_factory=lambda: Decimal('539000'))
    tope_imponible_uf: Decimal = field(default_factory=lambda: Decimal('90'))
    tramos_impuesto: list = field(default_factory=list)  # list[TramoImpuesto]

    # Flags
    afecto_impuesto_unico: bool = True
    afecto_leyes_sociales: bool = True


@dataclass
class CalculatorResult:
    # Paso 1: ajuste proporcional por ausencias y atrasos
    sueldo_base_ajustado: Decimal
    descuento_ausencias: Decimal
    descuento_licencias: Decimal
    descuento_atrasos: Decimal

    # Paso 2: gratificación legal
    gratificacion_legal: Decimal

    # Paso 3: bases de cálculo
    base_imponible: Decimal
    tope_imponible_pesos: Decimal
    base_afecta: Decimal

    # Paso 4: AFP
    descuento_afp: Decimal

    # Paso 5: Salud
    descuento_fondo_salud: Decimal
    descuento_adicional_isapre: Decimal

    # Paso 6: Cesantía
    descuento_cesantia: Decimal

    # Paso 7: Impuesto Renta
    renta_tributable: Decimal
    descuento_impuesto_renta: Decimal

    # Paso 8: Totales
    total_haberes_no_imponibles: Decimal
    total_bruto: Decimal
    total_descuentos_legales: Decimal
    total_descuentos_adicionales: Decimal
    sueldo_liquido: Decimal


def _calcular_impuesto_renta(
    base_imponible: Decimal,
    tramos: list,
    afecto: bool,
) -> Decimal:
    if not afecto or not tramos:
        return Decimal('0')

    for tramo in tramos:
        hasta = tramo.hasta_clp
        en_tramo = (
            base_imponible >= tramo.desde_clp
            and (hasta is None or base_imponible <= hasta)
        )
        if en_tramo:
            impuesto = base_imponible * tramo.factor - tramo.cantidad_a_rebajar
            return _round(max(Decimal('0'), impuesto))

    return Decimal('0')


def calcular_liquidacion(inp: CalculatorInput) -> CalculatorResult:
    """
    Pure calculation of Chilean payroll following FR-005 order.
    All monetary values use Decimal to avoid floating-point errors.
    """
    ZERO = Decimal('0')

    # ── Paso 1: Ajuste proporcional por ausencias/licencias/atrasos ──
    dias_contrato = _d(inp.dias_trabajados) if inp.dias_trabajados > 0 else _d(30)
    dias_a_descontar = _d(inp.dias_ausencia) + _d(inp.dias_licencia)
    dias_efectivos = dias_contrato - dias_a_descontar
    dias_efectivos = max(ZERO, dias_efectivos)
    suma_otros_haberes = sum((_d(m) for _, m in inp.otros_haberes), ZERO)

    sueldo_ajustado = _round(_d(inp.sueldo_base) * dias_efectivos / dias_contrato)

    descuento_ausencias = _round(_d(inp.sueldo_base) * _d(inp.dias_ausencia) / dias_contrato) if inp.dias_ausencia > 0 else ZERO
    descuento_licencias = _round(_d(inp.sueldo_base) * _d(inp.dias_licencia) / dias_contrato) if inp.dias_licencia > 0 else ZERO

    descuento_atrasos = ZERO
    if _d(inp.horas_atrasos) > ZERO and dias_contrato > ZERO:
        valor_hora = _d(inp.sueldo_base) / (dias_contrato * _d(8))
        descuento_atrasos = _round(valor_hora * _d(inp.horas_atrasos))

    sueldo_base_ajustado = _round(sueldo_ajustado + suma_otros_haberes)
    sueldo_base_ajustado = max(ZERO, sueldo_base_ajustado)
   

    # ── Paso 2: Gratificación legal ──
    # Art. 50 CT: annual cap = 4.75 × IMM; divided by 12 for monthly payroll
    gratificacion_calculada = _round(sueldo_base_ajustado * Decimal('0.25'))
    gratificacion_tope = _round(_d(inp.imm_mensual) * Decimal('4.75') / Decimal('12'))
    gratificacion_legal = min(gratificacion_calculada, gratificacion_tope)

    # ── Paso 3: Base imponible y tope ──
    base_imponible = _round(
        sueldo_base_ajustado
        + gratificacion_legal
        - descuento_atrasos
    )

    tope_imponible_pesos = _round(_d(inp.tope_imponible_uf) * _d(inp.valor_uf))
    if tope_imponible_pesos <= ZERO:
        base_afecta = base_imponible
    else:
        base_afecta = min(base_imponible, tope_imponible_pesos)

    # ── Paso 4: AFP ──
    tasa_afp = ZERO
    descuento_afp = ZERO
    if inp.afecto_leyes_sociales:
        tasa_afp = Decimal('0.10') + _d(inp.comision_afp)
        descuento_afp = _round(base_afecta * tasa_afp)

    # ── Paso 5: Salud ──
    descuento_fondo_salud = _round(base_afecta * Decimal('0.07'))

    descuento_adicional_isapre = ZERO
    valor_plan_uf = _d(inp.valor_plan_isapre_uf)
    if valor_plan_uf > ZERO and _d(inp.valor_uf) > ZERO:
        costo_plan_pesos = _round(valor_plan_uf * _d(inp.valor_uf))
        adicional = costo_plan_pesos - descuento_fondo_salud
        descuento_adicional_isapre = max(ZERO, adicional)
    
    # ── Paso 6: Seguro Cesantía (sobre base imponible completa, sin tope) ──
    descuento_cesantia = ZERO
    if inp.afecto_seguro_cesantia:
        descuento_cesantia = _round(base_imponible * Decimal('0.006'))

    descuento_tributable = descuento_afp + descuento_fondo_salud + descuento_cesantia
    renta_tributable = _round(base_imponible - descuento_tributable)

    # ── Paso 7: Impuesto Renta ──
    descuento_impuesto_renta = ZERO
    if inp.afecto_impuesto_unico:
        descuento_impuesto_renta = _calcular_impuesto_renta(
            renta_tributable, inp.tramos_impuesto, inp.afecto_impuesto_unico
        )

    # ── Paso 8: Totales ──
    suma_otros_no_imp = sum((_d(m) for _, m in inp.otros_no_imponibles), ZERO)
    total_haberes_no_imponibles = _round(suma_otros_no_imp)

    total_bruto = _round(base_imponible + total_haberes_no_imponibles)

    total_descuentos_legales = _round(
        descuento_afp
        + descuento_fondo_salud
        + descuento_adicional_isapre
        + descuento_cesantia
        + descuento_impuesto_renta
    )

    suma_otros_desc = sum((_d(m) for _, m in inp.otros_descuentos), ZERO)
    total_descuentos_adicionales = _round(suma_otros_desc)

    sueldo_liquido = _round(
        total_bruto
        - total_descuentos_legales
        - total_descuentos_adicionales
    )

    return CalculatorResult(
        sueldo_base_ajustado=sueldo_base_ajustado,
        descuento_ausencias=descuento_ausencias,
        descuento_licencias=descuento_licencias,
        descuento_atrasos=descuento_atrasos,
        gratificacion_legal=gratificacion_legal,
        base_imponible=base_imponible,
        tope_imponible_pesos=tope_imponible_pesos,
        base_afecta=base_afecta,
        descuento_afp=descuento_afp,
        descuento_fondo_salud=descuento_fondo_salud,
        descuento_adicional_isapre=descuento_adicional_isapre,
        descuento_cesantia=descuento_cesantia,
        renta_tributable=renta_tributable,
        descuento_impuesto_renta=descuento_impuesto_renta,
        total_haberes_no_imponibles=total_haberes_no_imponibles,
        total_bruto=total_bruto,
        total_descuentos_legales=total_descuentos_legales,
        total_descuentos_adicionales=total_descuentos_adicionales,
        sueldo_liquido=sueldo_liquido,
    )

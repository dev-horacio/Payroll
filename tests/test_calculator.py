"""
Unit tests for payroll/services/calculator.py — Constitution Principle V.
Tests cover all 9 calculation steps from FR-005.
No database access; purely functional tests.
"""
from decimal import Decimal
import pytest

from payroll.services.calculator import (
    CalculatorInput,
    CalculatorResult,
    TramoImpuesto,
    calcular_liquidacion,
)


# ── Fixtures ────────────────────────────────────────────────────────────────

IMM_2026 = Decimal('500000')
VALOR_UF = Decimal('38500')  # representative value

# SII segunda categoría May 2026 — brackets in CLP (UTM = $71,506 reference)
TRAMOS_SII = [
    TramoImpuesto(Decimal('0'), Decimal('965331.00'), Decimal('0.0000'), Decimal('0.00')),
    TramoImpuesto(Decimal('965331.01'), Decimal('2145180.00'), Decimal('0.0400'), Decimal('38613.24')),
    TramoImpuesto(Decimal('2145180.01'), Decimal('3575300.00'), Decimal('0.0800'), Decimal('124420.44')),
    TramoImpuesto(Decimal('3575300.01'), Decimal('5005420.00'), Decimal('0.1350'), Decimal('321061.94')),
    TramoImpuesto(Decimal('5005420.01'), Decimal('6435540.00'), Decimal('0.2300'), Decimal('796576.84')),
    TramoImpuesto(Decimal('6435540.01'), Decimal('8580720.00'), Decimal('0.3040'), Decimal('1272806.80')),
    TramoImpuesto(Decimal('8580720.01'), Decimal('22166860.00'), Decimal('0.3500'), Decimal('1667519.92')),
    TramoImpuesto(Decimal('22166860.01'), None, Decimal('0.4000'), Decimal('2775862.92')),
]


def base_input(**overrides) -> CalculatorInput:
    """Return a standard CalculatorInput with sensible defaults."""
    defaults = dict(
        sueldo_base=Decimal('800000'),
        dias_trabajados=30,
        dias_ausencia=0,
        dias_licencia=0,
        horas_atrasos=Decimal('0'),
        comision_afp=Decimal('0.0127'),
        afecto_seguro_cesantia=True,
        valor_plan_isapre_uf=Decimal('0'),
        valor_uf=VALOR_UF,
        imm_mensual=IMM_2026,
        tope_imponible_uf=Decimal('90'),
        tramos_impuesto=TRAMOS_SII,
        afecto_impuesto_unico=True,
    )
    defaults.update(overrides)
    return CalculatorInput(**defaults)


# ── Step 1: Proportional discount for absences ───────────────────────────────

class TestDescuentoProporcional:
    def test_sin_ausencias_no_descuento(self):
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('800000'), dias_ausencia=0))
        assert r.sueldo_base_ajustado == Decimal('800000')

    def test_dos_dias_ausencia(self):
        r = calcular_liquidacion(base_input(
            sueldo_base=Decimal('900000'), dias_trabajados=30, dias_ausencia=2
        ))
        expected = Decimal('900000') * Decimal('28') / Decimal('30')
        from decimal import ROUND_HALF_UP
        expected = expected.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        assert r.sueldo_base_ajustado == expected

    def test_licencia_medica_descuento(self):
        r = calcular_liquidacion(base_input(dias_licencia=5, dias_ausencia=0))
        assert r.sueldo_base_ajustado < Decimal('800000')

    def test_ausencias_mas_licencia(self):
        r = calcular_liquidacion(base_input(dias_ausencia=2, dias_licencia=3))
        expected_ratio = Decimal('25') / Decimal('30')
        expected = (Decimal('800000') * expected_ratio).quantize(Decimal('0.01'))
        assert abs(r.sueldo_base_ajustado - expected) <= Decimal('1')

    def test_horas_atrasos_descuento(self):
        r_sin = calcular_liquidacion(base_input(horas_atrasos=Decimal('0')))
        r_con = calcular_liquidacion(base_input(horas_atrasos=Decimal('8')))
        assert r_con.descuento_atrasos > Decimal('0')
        assert r_con.base_imponible < r_sin.base_imponible

    def test_ausencia_total_sueldo_cero(self):
        r = calcular_liquidacion(base_input(dias_ausencia=30))
        assert r.sueldo_base_ajustado == Decimal('0')

    def test_sueldo_ajustado_no_negativo(self):
        r = calcular_liquidacion(base_input(dias_ausencia=35))
        assert r.sueldo_base_ajustado >= Decimal('0')


# ── Step 2: Gratificación legal ──────────────────────────────────────────────

class TestGratificacionLegal:
    def test_gratificacion_es_25_porciento_base(self):
        # sueldo $600,000 is below the cap threshold (~$791,667), so 25% applies
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('600000')))
        assert r.gratificacion_legal == Decimal('150000')

    def test_tope_imm_aplicado_sueldo_alto(self):
        from decimal import ROUND_HALF_UP
        # Monthly cap = 4.75 × IMM / 12; triggers when 25% of sueldo > cap (~base > 791,667)
        tope = (IMM_2026 * Decimal('4.75') / Decimal('12')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('10000000')))
        assert r.gratificacion_legal == tope

    def test_gratificacion_menor_tope_imm(self):
        # sueldo $700,000: 25% = $175,000 < cap $197,916.67 — not capped
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('700000')))
        expected = (Decimal('700000') * Decimal('0.25')).quantize(Decimal('0.01'))
        assert r.gratificacion_legal == expected


# ── Step 3: Base imponible ───────────────────────────────────────────────────

class TestBaseImponible:
    def test_base_imponible_incluye_haberes(self):
        r = calcular_liquidacion(base_input(otros_haberes=[
            ('Aguinaldo', Decimal('50000')),
            ('Bono', Decimal('30000')),
        ]))
        # sueldo_base_ajustado already includes otros_haberes; base_imponible = sueldo_base_ajustado + gratificacion_legal
        assert r.base_imponible == r.sueldo_base_ajustado + r.gratificacion_legal

    def test_haberes_no_imponibles_no_en_base(self):
        r_sin = calcular_liquidacion(base_input())
        r_con = calcular_liquidacion(base_input(otros_no_imponibles=[
            ('Colación', Decimal('100000')), ('Movilización', Decimal('50000'))
        ]))
        assert r_sin.base_imponible == r_con.base_imponible


# ── Step 3b: Tope 90 UF ──────────────────────────────────────────────────────

class TestTopeImponible:
    def test_base_bajo_tope_usa_base_completa(self):
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('800000'), valor_uf=VALOR_UF))
        tope = Decimal('90') * VALOR_UF
        if r.base_imponible <= tope:
            assert r.base_afecta == r.base_imponible

    def test_sueldo_alto_limitado_por_tope_90uf(self):
        tope_pesos = Decimal('90') * VALOR_UF
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('6000000'), valor_uf=VALOR_UF))
        assert r.base_afecta == tope_pesos

    def test_tope_imponible_pesos_calculado_correctamente(self):
        r = calcular_liquidacion(base_input(tope_imponible_uf=Decimal('90'), valor_uf=VALOR_UF))
        assert r.tope_imponible_pesos == Decimal('90') * VALOR_UF


# ── Step 4: AFP ──────────────────────────────────────────────────────────────

class TestAFP:
    def test_afp_tasa_10_mas_comision(self):
        comision = Decimal('0.0127')
        r = calcular_liquidacion(base_input(comision_afp=comision))
        tasa = Decimal('0.10') + comision
        expected = (r.base_afecta * tasa).quantize(Decimal('0.01'))
        assert r.descuento_afp == expected

    def test_afp_sin_comision(self):
        r = calcular_liquidacion(base_input(comision_afp=Decimal('0')))
        expected = (r.base_afecta * Decimal('0.10')).quantize(Decimal('0.01'))
        assert r.descuento_afp == expected

    def test_afp_positivo(self):
        r = calcular_liquidacion(base_input())
        assert r.descuento_afp > Decimal('0')


# ── Step 5: ISAPRE / Fonasa ──────────────────────────────────────────────────

class TestSalud:
    def test_fonasa_solo_paga_7_porciento(self):
        r = calcular_liquidacion(base_input(valor_plan_isapre_uf=Decimal('0')))
        expected_salud = (r.base_afecta * Decimal('0.07')).quantize(Decimal('0.01'))
        assert r.descuento_fondo_salud == expected_salud
        assert r.descuento_adicional_isapre == Decimal('0')

    def test_isapre_adicional_cuando_plan_mayor_7_porciento(self):
        valor_uf = Decimal('38500')
        plan_uf = Decimal('4.5')
        r = calcular_liquidacion(base_input(
            sueldo_base=Decimal('800000'),
            valor_plan_isapre_uf=plan_uf,
            valor_uf=valor_uf,
        ))
        costo_plan = (plan_uf * valor_uf).quantize(Decimal('0.01'))
        if costo_plan > r.descuento_fondo_salud:
            assert r.descuento_adicional_isapre == costo_plan - r.descuento_fondo_salud
        else:
            assert r.descuento_adicional_isapre == Decimal('0')

    def test_adicional_isapre_no_negativo(self):
        r = calcular_liquidacion(base_input(valor_plan_isapre_uf=Decimal('0.5'), valor_uf=VALOR_UF))
        assert r.descuento_adicional_isapre >= Decimal('0')


# ── Step 6: Seguro Cesantía ──────────────────────────────────────────────────

class TestCesantia:
    def test_cesantia_06_sobre_base_imponible(self):
        r = calcular_liquidacion(base_input())
        expected = (r.base_imponible * Decimal('0.006')).quantize(Decimal('0.01'))
        assert r.descuento_cesantia == expected

    def test_cesantia_no_afecto(self):
        r = calcular_liquidacion(base_input(afecto_seguro_cesantia=False))
        assert r.descuento_cesantia == Decimal('0')

    def test_cesantia_no_usa_tope_90uf(self):
        """Cesantía is calculated on full base_imponible, not base_afecta."""
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('6000000'), valor_uf=VALOR_UF))
        expected_on_full = (r.base_imponible * Decimal('0.006')).quantize(Decimal('0.01'))
        expected_on_capped = (r.base_afecta * Decimal('0.006')).quantize(Decimal('0.01'))
        # base_imponible > base_afecta for high salaries
        assert r.descuento_cesantia == expected_on_full
        assert r.descuento_cesantia != expected_on_capped


# ── Step 7: Impuesto Renta ───────────────────────────────────────────────────

class TestImpuestoRenta:
    def test_sueldo_bajo_exento(self):
        # Below $965,331 (tramo 1, 0%) — exempt
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('500000')))
        assert r.descuento_impuesto_renta == Decimal('0')

    def test_sueldo_medio_paga_impuesto(self):
        # $1,500,000 — tramo 2 (4%)
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('1500000')))
        assert r.descuento_impuesto_renta > Decimal('0')

    def test_no_afecto_impuesto_unico_exento(self):
        r = calcular_liquidacion(base_input(
            sueldo_base=Decimal('3000000'), afecto_impuesto_unico=False
        ))
        assert r.descuento_impuesto_renta == Decimal('0')

    def test_impuesto_no_negativo(self):
        r = calcular_liquidacion(base_input())
        assert r.descuento_impuesto_renta >= Decimal('0')

    def test_sueldo_alto_tramo_superior(self):
        # $25,000,000 — top bracket (40%)
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('25000000')))
        assert r.descuento_impuesto_renta > Decimal('0')


# ── Steps 8–9: Totals ────────────────────────────────────────────────────────

class TestTotales:
    def test_total_bruto_incluye_no_imponibles(self):
        r = calcular_liquidacion(base_input(otros_no_imponibles=[
            ('Colación', Decimal('50000')), ('Movilización', Decimal('30000'))
        ]))
        assert r.total_bruto == r.base_imponible + r.total_haberes_no_imponibles

    def test_sueldo_liquido_formula(self):
        r = calcular_liquidacion(base_input())
        expected = (
            r.total_bruto
            - r.total_descuentos_legales
            - r.total_descuentos_adicionales
        )
        assert r.sueldo_liquido == expected

    def test_anticipo_reduce_liquido(self):
        r_sin = calcular_liquidacion(base_input())
        r_con = calcular_liquidacion(base_input(otros_descuentos=[('Anticipo', Decimal('100000'))]))
        assert r_con.sueldo_liquido == r_sin.sueldo_liquido - Decimal('100000')

    def test_otros_no_imponibles_en_total(self):
        items = [('Vales', Decimal('20000')), ('Seguro vida', Decimal('15000'))]
        r = calcular_liquidacion(base_input(otros_no_imponibles=items))
        assert r.total_haberes_no_imponibles == Decimal('35000')

    def test_resultado_determinista(self):
        """Same input always produces the same output."""
        inp = base_input(sueldo_base=Decimal('750000'), dias_ausencia=1)
        r1 = calcular_liquidacion(inp)
        r2 = calcular_liquidacion(inp)
        assert r1.sueldo_liquido == r2.sueldo_liquido

    def test_caso_real_sueldo_800000(self):
        """
        Concrete verification for a $800,000 base with no absences, Fonasa, Habitat AFP 1.27%.
        Sueldo $800,000 exceeds the cap threshold (~$791,667), so gratificación is capped.
        Monthly cap = 4.75 × 500,000 / 12 = 197,916.67
        """
        r = calcular_liquidacion(base_input(
            sueldo_base=Decimal('800000'),
            comision_afp=Decimal('0.0127'),
            valor_plan_isapre_uf=Decimal('0'),
            valor_uf=VALOR_UF,
        ))
        # sueldo_base_ajustado = 800,000 (no absences)
        assert r.sueldo_base_ajustado == Decimal('800000')
        # gratif capped at 4.75*500000/12 = 197,916.67 (25% of 800000=200000 > cap)
        assert r.gratificacion_legal == Decimal('197916.67')
        # base_imponible = 800,000 + 197,916.67 = 997,916.67
        assert r.base_imponible == Decimal('997916.67')
        # tope 90 UF * 38500 = 3,465,000 — base imponible is well below tope
        assert r.base_afecta == Decimal('997916.67')
        # AFP = 11.27% * 997,916.67 = 112,465.21
        assert r.descuento_afp == Decimal('112465.21')
        # Fondo salud = 7% * 997,916.67 = 69,854.17
        assert r.descuento_fondo_salud == Decimal('69854.17')
        # Fonasa: no additional
        assert r.descuento_adicional_isapre == Decimal('0')
        # Cesantía = 0.6% * 997,916.67 = 5,987.50
        assert r.descuento_cesantia == Decimal('5987.50')
        # Sueldo líquido satisfies the fundamental identity
        assert r.sueldo_liquido == (
            r.total_bruto - r.total_descuentos_legales - r.total_descuentos_adicionales
        )

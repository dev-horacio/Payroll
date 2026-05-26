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

UTM_2026 = Decimal('68107')
IMM_2026 = Decimal('500000')
VALOR_UF = Decimal('38500')  # representative value

TRAMOS_SII = [
    TramoImpuesto(Decimal('0'), Decimal('13.5'), Decimal('0'), Decimal('0'), UTM_2026),
    TramoImpuesto(Decimal('13.5'), Decimal('30'), Decimal('0.04'), Decimal('0.54'), UTM_2026),
    TramoImpuesto(Decimal('30'), Decimal('50'), Decimal('0.08'), Decimal('1.74'), UTM_2026),
    TramoImpuesto(Decimal('50'), Decimal('70'), Decimal('0.135'), Decimal('4.49'), UTM_2026),
    TramoImpuesto(Decimal('70'), Decimal('90'), Decimal('0.23'), Decimal('11.14'), UTM_2026),
    TramoImpuesto(Decimal('90'), Decimal('120'), Decimal('0.30'), Decimal('17.44'), UTM_2026),
    TramoImpuesto(Decimal('120'), None, Decimal('0.35'), Decimal('23.44'), UTM_2026),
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
        assert r_con.sueldo_base_ajustado < r_sin.sueldo_base_ajustado

    def test_ausencia_total_sueldo_cero(self):
        r = calcular_liquidacion(base_input(dias_ausencia=30))
        assert r.sueldo_base_ajustado == Decimal('0')

    def test_sueldo_ajustado_no_negativo(self):
        r = calcular_liquidacion(base_input(dias_ausencia=35))
        assert r.sueldo_base_ajustado >= Decimal('0')


# ── Step 2: Gratificación legal ──────────────────────────────────────────────

class TestGratificacionLegal:
    def test_gratificacion_es_25_porciento_base(self):
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('800000')))
        assert r.gratificacion_legal == Decimal('200000')

    def test_tope_imm_aplicado_sueldo_alto(self):
        tope = (IMM_2026 * Decimal('4.75')).quantize(Decimal('0.01'))
        # Cap triggers when 25% of base > 4.75*IMM, i.e. base > 9,500,000
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('10000000')))
        assert r.gratificacion_legal == tope

    def test_gratificacion_menor_tope_imm(self):
        r = calcular_liquidacion(base_input(sueldo_base=Decimal('700000')))
        expected = (Decimal('700000') * Decimal('0.25')).quantize(Decimal('0.01'))
        assert r.gratificacion_legal == expected


# ── Step 3: Base imponible ───────────────────────────────────────────────────

class TestBaseImponible:
    def test_base_imponible_incluye_haberes(self):
        r = calcular_liquidacion(base_input(aguinaldo=Decimal('50000'), bono=Decimal('30000')))
        # base = sueldo_ajustado + gratif + aguinaldo + bono
        assert r.base_imponible == r.sueldo_base_ajustado + r.gratificacion_legal + Decimal('50000') + Decimal('30000')

    def test_haberes_no_imponibles_no_en_base(self):
        r_sin = calcular_liquidacion(base_input())
        r_con = calcular_liquidacion(base_input(colacion=Decimal('100000'), movilizacion=Decimal('50000')))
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
        # Below 13.5 UTM — exempt
        tope_exento = UTM_2026 * Decimal('13.5')
        r = calcular_liquidacion(base_input(sueldo_base=tope_exento * Decimal('0.5')))
        assert r.descuento_impuesto_renta == Decimal('0')

    def test_sueldo_medio_paga_impuesto(self):
        # ~ 20 UTM — second bracket (4%)
        base_20utm = UTM_2026 * Decimal('20')
        r = calcular_liquidacion(base_input(sueldo_base=base_20utm))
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
        # > 120 UTM — top bracket (35%)
        base_alta = UTM_2026 * Decimal('130')
        r = calcular_liquidacion(base_input(sueldo_base=base_alta))
        assert r.descuento_impuesto_renta > Decimal('0')


# ── Steps 8–9: Totals ────────────────────────────────────────────────────────

class TestTotales:
    def test_total_bruto_incluye_no_imponibles(self):
        r = calcular_liquidacion(base_input(colacion=Decimal('50000'), movilizacion=Decimal('30000')))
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
        r_con = calcular_liquidacion(base_input(anticipo=Decimal('100000')))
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
        All amounts rounded to nearest peso.
        """
        r = calcular_liquidacion(base_input(
            sueldo_base=Decimal('800000'),
            comision_afp=Decimal('0.0127'),
            valor_plan_isapre_uf=Decimal('0'),
            valor_uf=VALOR_UF,
        ))
        # sueldo_base_ajustado == 800000 (no absences)
        assert r.sueldo_base_ajustado == Decimal('800000')
        # gratif = 25% of 800000 = 200000 (< 4.75 * 500000 = 2,375,000)
        assert r.gratificacion_legal == Decimal('200000')
        # base_imponible = 800000 + 200000 = 1,000,000
        assert r.base_imponible == Decimal('1000000')
        # tope 90 UF * 38500 = 3,465,000 — base imponible is below tope
        assert r.base_afecta == Decimal('1000000')
        # AFP = (10% + 1.27%) * 1,000,000 = 112,700
        assert r.descuento_afp == Decimal('112700')
        # Fondo salud = 7% * 1,000,000 = 70,000
        assert r.descuento_fondo_salud == Decimal('70000')
        # Fonasa: no additional
        assert r.descuento_adicional_isapre == Decimal('0')
        # Cesantía = 0.6% * 1,000,000 = 6,000
        assert r.descuento_cesantia == Decimal('6000')
        # Sueldo líquido = 1,000,000 - AFP - salud - cesantía - impuesto
        assert r.sueldo_liquido == (
            r.total_bruto - r.total_descuentos_legales - r.total_descuentos_adicionales
        )

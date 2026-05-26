# Contract: Calculator Service

**File**: `payroll/services/calculator.py`  
**Type**: Pure function module (no side effects, no DB access)

## Interface

```python
def calcular_liquidacion(input: CalculatorInput) -> CalculatorResult:
    ...
```

## Input

```python
@dataclass
class CalculatorInput:
    # Empleado
    sueldo_base: Decimal           # ingresado por administrador
    aguinaldo: Decimal             # default 0
    bono: Decimal                  # default 0
    colacion: Decimal              # default 0
    movilizacion: Decimal          # default 0
    otros_no_imponibles: list[tuple[str, Decimal]]  # [(concepto, monto)]
    anticipo: Decimal              # default 0
    otros_descuentos: list[tuple[str, Decimal]]    # [(concepto, monto)]

    # Asistencia (del período)
    dias_trabajados: int           # días contractuales
    dias_ausencia: int
    dias_licencia: int
    horas_atrasos: Decimal

    # AFP (del perfil)
    comision_afp: Decimal          # ej: Decimal('0.0130')
    afecto_seguro_cesantia: bool

    # Salud (del perfil)
    valor_plan_isapre_uf: Decimal  # 0 = Fonasa

    # Período
    valor_uf: Decimal              # en pesos, del PeriodoUF

    # Parámetros legales
    imm_mensual: Decimal           # en pesos
    tope_imponible_uf: Decimal     # default 90
    tramos_impuesto: list[TramoImpuesto]  # tabla UTM vigente

    # Flags
    afecto_impuesto_unico: bool
```

## Output

```python
@dataclass
class CalculatorResult:
    # Paso 1: ajuste proporcional
    sueldo_base_ajustado: Decimal

    # Paso 2: gratificación legal
    gratificacion_legal: Decimal

    # Paso 3: bases de cálculo
    base_imponible: Decimal        # sueldo_base_ajustado + gratificacion + aguinaldo + bono
    tope_imponible_pesos: Decimal  # 90 UF × valor_uf
    base_afecta: Decimal           # min(base_imponible, tope_imponible_pesos)

    # Paso 4: AFP
    descuento_afp: Decimal         # (10% + comision_afp) × base_afecta

    # Paso 5: Salud
    descuento_fondo_salud: Decimal     # 7% × base_afecta
    descuento_adicional_isapre: Decimal  # max(0, plan_uf × valor_uf - fondo_salud)

    # Paso 6: Cesantía
    descuento_cesantia: Decimal    # 0.6% × base_imponible (sin tope)

    # Paso 7: Impuesto Renta
    descuento_impuesto_renta: Decimal

    # Paso 8: Totales
    total_haberes_no_imponibles: Decimal
    total_bruto: Decimal           # base_imponible + haberes_no_imponibles
    total_descuentos_legales: Decimal
    total_descuentos_adicionales: Decimal
    sueldo_liquido: Decimal
```

## Guarantees

- Función pura: mismo input → mismo output siempre
- No accede a base de datos
- No genera excepciones por valores de negocio (sueldo bajo IMM genera advertencia en capa de vista, no error aquí)
- Todos los valores monetarios son `Decimal` (no `float`)
- `sueldo_liquido` puede ser negativo (si descuentos > bruto); la vista muestra advertencia

# Contract: Document Generation Service

**File**: `payroll/services/document.py`  
**Type**: Pure function module (no DB access; returns bytes)

## Interface

```python
def generar_pdf_liquidacion(data: DocumentInput) -> bytes:
    """Returns PDF binary content ready for download or attachment."""
    ...
```

## Input

```python
@dataclass
class DocumentInput:
    # Empresa (de ConfiguracionEmpresa)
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

    # Asistencia del período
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
    otros_no_imponibles: list[tuple[str, Decimal]]

    # Bases y topes
    base_imponible: Decimal
    tope_imponible_pesos: Decimal
    base_afecta: Decimal

    # Descuentos legales
    descuento_afp: Decimal
    comision_afp: Decimal
    descuento_fondo_salud: Decimal
    descuento_adicional_isapre: Decimal
    descuento_cesantia: Decimal
    descuento_impuesto_renta: Decimal

    # Descuentos adicionales
    anticipo: Decimal
    otros_descuentos: list[tuple[str, Decimal]]

    # Totales
    total_bruto: Decimal
    sueldo_liquido: Decimal
```

## Output

- `bytes`: contenido binario del archivo PDF
- Nombre de archivo sugerido: `liquidacion_{rut}_{anio}{mes:02d}.pdf` (responsabilidad de la vista)

## Guarantees

- Función pura: mismo input → mismo PDF (contenido equivalente)
- No accede a base de datos
- No envía emails
- Lanza `DocumentGenerationError` si falla la generación (capturado en la vista)
- Formato: A4, portrait, tipografía estándar (reportlab)

## PDF Layout

```
[Encabezado]
Razón Social | RUT Empresa | Dirección | Giro

[Datos Empleado]
Nombre | RUT | Cargo | Fecha Ingreso | AFP | Jornada | Forma de Pago

[Período]
Mes/Año | Valor UF | Días Trabajados | Ausencias | Licencias | Atrasos

[Tabla Haberes]
Concepto           | Imponible | No Imponible
Sueldo Base Ajust. |    X      |
Gratificación      |    X      |
Aguinaldo          |    X      |
Bono               |    X      |
Colación           |           |     X
Movilización       |           |     X
Otros NI           |           |     X
─────────────────────────────────────────────
TOTAL BRUTO        |    X      |     X    = X

[Tabla Descuentos]
AFP (10% + X%)      |    X
Fondo de Salud 7%   |    X
Adicional ISAPRE    |    X
Seguro Cesantía 0.6%|    X
Impuesto a la Renta |    X
Anticipo            |    X
Otros Descuentos    |    X
─────────────────────────────
TOTAL DESCUENTOS    |    X

[Pie]
SUELDO LÍQUIDO A PAGAR: $X
```

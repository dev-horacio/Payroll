# Data Model: App de Liquidación de Sueldos

**Branch**: `001-payroll-liquidation` | **Date**: 2026-05-24

## Overview

Siete modelos Django en la app `payroll`. El modelo `UsuarioAdmin` se implementa como el `User` built-in de Django (is_staff=True) más un validador de contraseña custom — no requiere modelo extra.

## Entity Relationship Summary

```
User (Django built-in)
  ↕ (administradores del sistema)

ConfiguracionEmpresa (1 registro global)
ParametrosLegales (1 registro global)
TramosImpuesto (N registros, 1 por tramo UTM)

PeriodoUF
  └─ período (mes, año) → valor UF

Empleado
  ├─ 1:N → Liquidacion
  └─ 1:N → EmailLog (via Liquidacion)

Liquidacion
  ├─ N:1 → Empleado
  ├─ N:1 → PeriodoUF
  ├─ 1:N → LiquidacionItem (haberes no imponibles extra, otros descuentos)
  └─ 1:N → EmailLog
```

## Django Models

### `Empleado`

```python
class Empleado(models.Model):
    # Datos personales
    nombre_completo     = models.CharField(max_length=200)
    rut                 = models.CharField(max_length=12, unique=True)  # "12.345.678-9"
    fecha_nacimiento    = models.DateField()
    email               = models.EmailField(blank=True)
    telefono            = models.CharField(max_length=20, blank=True)

    # Datos laborales
    cargo               = models.CharField(max_length=100)
    fecha_ingreso       = models.DateField()
    centro_costo        = models.CharField(max_length=100, blank=True)
    jornada             = models.CharField(max_length=10, choices=[('FULL','Full-time'),('PART','Part-time')])
    forma_pago          = models.CharField(max_length=50, choices=[('DEPOSITO','Depósito'),('CHEQUE','Cheque'),('EFECTIVO','Efectivo')])
    dias_trabajados     = models.PositiveSmallIntegerField(default=30)  # días contractuales

    # Flags legales
    afecto_leyes_sociales   = models.BooleanField(default=True)
    afecto_seguro_cesantia  = models.BooleanField(default=True)
    afecto_impuesto_unico   = models.BooleanField(default=True)

    # AFP
    nombre_afp          = models.CharField(max_length=100)
    comision_afp        = models.DecimalField(max_digits=5, decimal_places=4)  # ej: 0.0130

    # Salud
    valor_plan_isapre_uf = models.DecimalField(max_digits=8, decimal_places=4, default=0)
    # 0 indica Fonasa

    # Defaults para liquidación (ajustables por período)
    dias_ausencia_default  = models.PositiveSmallIntegerField(default=0)
    dias_licencia_default  = models.PositiveSmallIntegerField(default=0)
    horas_atrasos_default  = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    # Soft delete
    activo              = models.BooleanField(default=True, db_index=True)
    fecha_eliminacion   = models.DateTimeField(null=True, blank=True)

    created_at          = models.DateTimeField(auto_now_add=True)
    updated_at          = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['nombre_completo']
```

**Validation rules**:
- `rut`: formato `XX.XXX.XXX-X` o `XXXXXXXX-X`; dígito verificador válido (módulo 11); único
- `comision_afp`: 0.0000 – 0.9999 (decimal 4 places)
- `valor_plan_isapre_uf`: ≥ 0
- `dias_trabajados`: 1–31

---

### `PeriodoUF`

```python
class PeriodoUF(models.Model):
    mes     = models.PositiveSmallIntegerField()   # 1–12
    anio    = models.PositiveSmallIntegerField()   # ej: 2026
    valor   = models.DecimalField(max_digits=10, decimal_places=2)  # en pesos

    class Meta:
        unique_together = ('mes', 'anio')
        ordering = ['-anio', '-mes']
```

**Validation rules**:
- `mes`: 1–12
- `valor`: > 0

---

### `Liquidacion`

```python
class Liquidacion(models.Model):
    class Estado(models.TextChoices):
        BORRADOR = 'B', 'Borrador'
        ENVIADA  = 'E', 'Enviada'

    empleado        = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name='liquidaciones')
    periodo_uf      = models.ForeignKey(PeriodoUF, on_delete=models.PROTECT)

    # Período
    mes             = models.PositiveSmallIntegerField()
    anio            = models.PositiveSmallIntegerField()

    # Ajustes del período (pre-poblados desde empleado, editables)
    dias_ausencia   = models.PositiveSmallIntegerField(default=0)
    dias_licencia   = models.PositiveSmallIntegerField(default=0)
    horas_atrasos   = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    # Haberes imponibles (ingresados)
    sueldo_base     = models.DecimalField(max_digits=12, decimal_places=2)
    aguinaldo       = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    bono            = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Haberes no imponibles (ingresados)
    colacion        = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    movilizacion    = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Descuentos adicionales (ingresados)
    anticipo        = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Calculados (guardados en DB para historial y PDF)
    sueldo_base_ajustado        = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    gratificacion_legal         = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    base_imponible              = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    base_afecta                 = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tope_imponible_pesos        = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    descuento_afp               = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_fondo_salud       = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_adicional_isapre  = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_cesantia          = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_impuesto_renta    = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    total_haberes_no_imponibles = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_bruto                 = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sueldo_liquido              = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    estado          = models.CharField(max_length=1, choices=Estado.choices, default=Estado.BORRADOR, db_index=True)
    fecha_envio     = models.DateTimeField(null=True, blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('empleado', 'mes', 'anio')
        ordering = ['-anio', '-mes', 'empleado__nombre_completo']
```

**State transitions**:
- `BORRADOR` → `ENVIADA`: al enviar email exitosamente (irreversible)
- `ENVIADA`: solo lectura; no se puede editar ni eliminar

**Validation rules**:
- `sueldo_base`: > 0
- No puede existir más de una liquidación por (empleado, mes, año)

---

### `LiquidacionItem`

Líneas de "Otros no imponibles" y "Otros descuentos".

```python
class LiquidacionItem(models.Model):
    class Tipo(models.TextChoices):
        NO_IMPONIBLE = 'NI', 'Haber No Imponible'
        DESCUENTO    = 'DC', 'Descuento'

    liquidacion = models.ForeignKey(Liquidacion, on_delete=models.CASCADE, related_name='items')
    tipo        = models.CharField(max_length=2, choices=Tipo.choices)
    concepto    = models.CharField(max_length=200)
    monto       = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ['tipo', 'concepto']
```

---

### `EmailLog`

```python
class EmailLog(models.Model):
    class Estado(models.TextChoices):
        EXITOSO = 'OK', 'Exitoso'
        FALLIDO = 'ERR', 'Fallido'

    liquidacion     = models.ForeignKey(Liquidacion, on_delete=models.PROTECT, related_name='email_logs')
    fecha_envio     = models.DateTimeField(auto_now_add=True)
    estado          = models.CharField(max_length=3, choices=Estado.choices)
    motivo_falla    = models.TextField(blank=True)
    email_destino   = models.EmailField()
    enviado_por     = models.ForeignKey('auth.User', null=True, on_delete=models.SET_NULL)
```

---

### `ConfiguracionEmpresa`

```python
class ConfiguracionEmpresa(models.Model):
    razon_social    = models.CharField(max_length=200)
    rut_empresa     = models.CharField(max_length=12)
    direccion       = models.CharField(max_length=300)
    giro            = models.CharField(max_length=200)
    telefono        = models.CharField(max_length=20, blank=True)

    # Singleton pattern: siempre pk=1
    class Meta:
        verbose_name = 'Configuración de Empresa'
```

---

### `ParametrosLegales`

```python
class ParametrosLegales(models.Model):
    imm_mensual         = models.DecimalField(max_digits=12, decimal_places=2)  # pesos
    tope_imponible_uf   = models.DecimalField(max_digits=6, decimal_places=2, default=90)
    vigente_desde       = models.DateField()

    # Singleton: solo el registro más reciente se usa en cálculos

    class Meta:
        ordering = ['-vigente_desde']
        verbose_name_plural = 'Parámetros Legales'
```

---

### `TramosImpuesto`

```python
class TramosImpuesto(models.Model):
    desde_utm       = models.DecimalField(max_digits=8, decimal_places=4)  # en UTM
    hasta_utm       = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)  # null = sin tope
    factor          = models.DecimalField(max_digits=5, decimal_places=4)  # tasa marginal
    descuento_utm   = models.DecimalField(max_digits=8, decimal_places=4)  # cantidad fija en UTM
    utm_vigente     = models.DecimalField(max_digits=10, decimal_places=2)  # valor UTM en pesos

    class Meta:
        ordering = ['desde_utm']
        verbose_name_plural = 'Tramos de Impuesto'
```

**Nota**: El impuesto renta se calcula: `max(0, base_imponible × factor − descuento_utm × utm_vigente)` para el tramo correspondiente.

## Migration Strategy

1. `python manage.py makemigrations payroll`
2. `python manage.py migrate`
3. Fixture inicial en `payroll/fixtures/initial_data.json`:
   - `ParametrosLegales` con IMM 2026 (~$500.000 referencial)
   - `TramosImpuesto` con tabla SII vigente 2026
   - `ConfiguracionEmpresa` vacío (placeholder)

## Index Strategy

- `Empleado.rut`: `unique=True` implica índice
- `Empleado.activo`: `db_index=True` (filtros frecuentes)
- `Liquidacion.estado`: `db_index=True` (filtros frecuentes)
- `Liquidacion.unique_together(empleado, mes, anio)`: índice compuesto automático
- `PeriodoUF.unique_together(mes, anio)`: índice compuesto automático

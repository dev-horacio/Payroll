from django.db import models
from django.utils import timezone
from .validators import validate_rut


class EmployeeManager(models.Manager):
    def active(self):
        return self.filter(activo=True)

    def inactive(self):
        return self.filter(activo=False)


class Empleado(models.Model):
    JORNADA_CHOICES = [('FULL', 'Full-time'), ('PART', 'Part-time')]
    FORMA_PAGO_CHOICES = [
        ('DEPOSITO', 'Depósito bancario'),
        ('CHEQUE', 'Cheque'),
        ('EFECTIVO', 'Efectivo'),
    ]

    # Datos personales
    nombre_completo = models.CharField(max_length=200)
    rut = models.CharField(max_length=12, unique=True, validators=[validate_rut])
    fecha_nacimiento = models.DateField()
    email = models.EmailField(blank=True)
    telefono = models.CharField(max_length=20, blank=True)

    # Datos laborales
    cargo = models.CharField(max_length=100)
    fecha_ingreso = models.DateField()
    centro_costo = models.CharField(max_length=100, blank=True)
    jornada = models.CharField(max_length=4, choices=JORNADA_CHOICES, default='FULL')
    forma_pago = models.CharField(max_length=8, choices=FORMA_PAGO_CHOICES, default='DEPOSITO')
    dias_trabajados = models.PositiveSmallIntegerField(default=30)

    # Flags legales
    afecto_leyes_sociales = models.BooleanField(default=True)
    afecto_seguro_cesantia = models.BooleanField(default=True)
    afecto_impuesto_unico = models.BooleanField(default=True)

    # AFP
    nombre_afp = models.CharField(max_length=100)
    comision_afp = models.DecimalField(max_digits=5, decimal_places=4, default=0)

    # Salud (nombre_isapre vacío = Fonasa)
    nombre_isapre = models.CharField(max_length=100, blank=True, default='')
    valor_plan_isapre_uf = models.DecimalField(max_digits=8, decimal_places=4, default=0)

    # Defaults para liquidación (ajustables por período)
    dias_ausencia_default = models.PositiveSmallIntegerField(default=0)
    dias_licencia_default = models.PositiveSmallIntegerField(default=0)
    horas_atrasos_default = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    # Soft delete
    activo = models.BooleanField(default=True, db_index=True)
    fecha_eliminacion = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EmployeeManager()

    class Meta:
        ordering = ['nombre_completo']
        verbose_name = 'Empleado'
        verbose_name_plural = 'Empleados'

    def __str__(self):
        return f"{self.nombre_completo} ({self.rut})"

    def soft_delete(self):
        self.activo = False
        self.fecha_eliminacion = timezone.now()
        self.save(update_fields=['activo', 'fecha_eliminacion'])

    def reactivate(self):
        self.activo = True
        self.fecha_eliminacion = None
        self.save(update_fields=['activo', 'fecha_eliminacion'])

    @property
    def tiene_isapre(self):
        from decimal import Decimal
        return Decimal(str(self.valor_plan_isapre_uf)) > Decimal('0')


class PeriodoUF(models.Model):
    mes = models.PositiveSmallIntegerField()
    anio = models.PositiveSmallIntegerField()
    valor = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('mes', 'anio')
        ordering = ['-anio', '-mes']
        verbose_name = 'Valor UF por Período'
        verbose_name_plural = 'Valores UF por Período'

    def __str__(self):
        return f"UF {self.mes:02d}/{self.anio}: ${self.valor:,.2f}"

    @classmethod
    def get_for_period(cls, mes, anio):
        return cls.objects.filter(mes=mes, anio=anio).first()


class Liquidacion(models.Model):
    class Estado(models.TextChoices):
        BORRADOR = 'B', 'Borrador'
        ENVIADA = 'E', 'Enviada'

    empleado = models.ForeignKey(
        Empleado, on_delete=models.PROTECT, related_name='liquidaciones'
    )
    periodo_uf = models.ForeignKey(
        PeriodoUF, on_delete=models.PROTECT, related_name='liquidaciones'
    )

    mes = models.PositiveSmallIntegerField()
    anio = models.PositiveSmallIntegerField()

    dias_ausencia = models.PositiveSmallIntegerField(default=0)
    dias_licencia = models.PositiveSmallIntegerField(default=0)
    horas_atrasos = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    sueldo_base = models.DecimalField(max_digits=12, decimal_places=2)

    sueldo_base_ajustado = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_ausencias = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_licencias = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_atrasos = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    gratificacion_legal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    base_imponible = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    base_afecta = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tope_imponible_pesos = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    renta_tributable = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_afp = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_fondo_salud = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_adicional_isapre = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_cesantia = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento_impuesto_renta = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    total_haberes_no_imponibles = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_bruto = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sueldo_liquido = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    estado = models.CharField(
        max_length=1, choices=Estado.choices, default=Estado.BORRADOR, db_index=True
    )
    fecha_envio = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('empleado', 'mes', 'anio')
        ordering = ['-anio', '-mes', 'empleado__nombre_completo']
        verbose_name = 'Liquidación'
        verbose_name_plural = 'Liquidaciones'

    def __str__(self):
        return f"Liquidación {self.empleado.nombre_completo} {self.mes:02d}/{self.anio}"

    @property
    def periodo_label(self):
        meses = [
            '', 'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
            'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'
        ]
        return f"{meses[self.mes]} {self.anio}"

    @property
    def es_borrador(self):
        return self.estado == self.Estado.BORRADOR

    @property
    def es_enviada(self):
        return self.estado == self.Estado.ENVIADA

    @property
    def total_descuentos_legales(self):
        from decimal import Decimal
        z = Decimal('0')
        return (
            (self.descuento_afp or z)
            + (self.descuento_fondo_salud or z)
            + (self.descuento_adicional_isapre or z)
            + (self.descuento_cesantia or z)
            + (self.descuento_impuesto_renta or z)
        )

    @property
    def total_descuentos_adicionales(self):
        from decimal import Decimal
        extras = self.items.filter(tipo='DC').values_list('monto', flat=True)
        return sum((m for m in extras), Decimal('0'))

    def marcar_enviada(self):
        self.estado = self.Estado.ENVIADA
        self.fecha_envio = timezone.now()
        self.save(update_fields=['estado', 'fecha_envio'])


class LiquidacionItem(models.Model):
    class Tipo(models.TextChoices):
        HABER = 'HI', 'Haber Imponible'
        NO_IMPONIBLE = 'NI', 'Haber No Imponible'
        DESCUENTO = 'DC', 'Descuento'

    liquidacion = models.ForeignKey(
        Liquidacion, on_delete=models.CASCADE, related_name='items'
    )
    tipo = models.CharField(max_length=2, choices=Tipo.choices)
    concepto = models.CharField(max_length=200)
    monto = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ['tipo', 'concepto']
        verbose_name = 'Ítem de Liquidación'
        verbose_name_plural = 'Ítems de Liquidación'

    def __str__(self):
        return f"{self.get_tipo_display()} — {self.concepto}: ${self.monto:,.0f}"


class EmailLog(models.Model):
    class Estado(models.TextChoices):
        EXITOSO = 'OK', 'Exitoso'
        FALLIDO = 'ERR', 'Fallido'

    liquidacion = models.ForeignKey(
        Liquidacion, on_delete=models.PROTECT, related_name='email_logs'
    )
    fecha_envio = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=3, choices=Estado.choices)
    motivo_falla = models.TextField(blank=True)
    email_destino = models.EmailField()
    enviado_por = models.ForeignKey(
        'auth.User', null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ['-fecha_envio']
        verbose_name = 'Registro de Email'
        verbose_name_plural = 'Registros de Email'

    def __str__(self):
        return f"{self.get_estado_display()} → {self.email_destino}"


class ConfiguracionEmpresa(models.Model):
    razon_social = models.CharField(max_length=200)
    rut_empresa = models.CharField(max_length=12)
    direccion = models.CharField(max_length=300)
    giro = models.CharField(max_length=200)
    telefono = models.CharField(max_length=20, blank=True)
    logo = models.ImageField(upload_to='logos/', blank=True, null=True)

    class Meta:
        verbose_name = 'Configuración de Empresa'
        verbose_name_plural = 'Configuración de Empresa'

    def __str__(self):
        return self.razon_social or 'Empresa (sin configurar)'

    @classmethod
    def get_config(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class ParametrosLegales(models.Model):
    imm_mensual = models.DecimalField(max_digits=12, decimal_places=2)
    tope_imponible_uf = models.DecimalField(max_digits=6, decimal_places=2, default=90)
    vigente_desde = models.DateField()

    class Meta:
        ordering = ['-vigente_desde']
        verbose_name = 'Parámetros Legales'
        verbose_name_plural = 'Parámetros Legales'

    def __str__(self):
        return f"Parámetros desde {self.vigente_desde} — IMM ${self.imm_mensual:,.0f}"

    @classmethod
    def get_vigente(cls):
        return cls.objects.first()


class TramosImpuesto(models.Model):
    mes = models.PositiveSmallIntegerField()
    anio = models.PositiveSmallIntegerField()
    desde_clp = models.DecimalField(max_digits=14, decimal_places=2)
    hasta_clp = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    factor = models.DecimalField(max_digits=5, decimal_places=4)
    cantidad_a_rebajar = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        unique_together = ('mes', 'anio', 'desde_clp')
        ordering = ['-anio', '-mes', 'desde_clp']
        verbose_name = 'Tramo de Impuesto'
        verbose_name_plural = 'Tramos de Impuesto'

    def __str__(self):
        hasta = f"${self.hasta_clp:,.0f}" if self.hasta_clp else "∞"
        return f"{self.mes:02d}/{self.anio} — Tramo ${self.desde_clp:,.0f}–{hasta}: {self.factor*100:.1f}%"

    @classmethod
    def get_for_period(cls, mes, anio):
        return cls.objects.filter(mes=mes, anio=anio).order_by('desde_clp')

    @classmethod
    def periodos_disponibles(cls):
        return (
            cls.objects.values('mes', 'anio')
            .distinct()
            .order_by('-anio', '-mes')
        )


class ValorUTM(models.Model):
    mes = models.PositiveSmallIntegerField()
    anio = models.PositiveSmallIntegerField()
    valor = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('mes', 'anio')
        ordering = ['-anio', '-mes']
        verbose_name = 'Valor UTM por Período'
        verbose_name_plural = 'Valores UTM por Período'

    def __str__(self):
        return f"UTM {self.mes:02d}/{self.anio}: ${self.valor:,.2f}"

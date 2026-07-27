from django import forms
from django.core.exceptions import ValidationError

from .models import Empleado, Liquidacion, LiquidacionItem, PeriodoUF, ConfiguracionEmpresa, ParametrosLegales, TramosImpuesto, ValorUTM
from .validators import validate_rut


class BootstrapMixin:
    """Add Bootstrap 'form-control' / 'form-check-input' classes to all fields."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput, forms.RadioSelect)):
                widget.attrs.setdefault('class', 'form-check-input')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')


_AFP_CHOICES = [
    ('', '— Seleccione AFP —'),
    ('Uno', 'Uno'),
    ('Modelo', 'Modelo'),
    ('Planvital', 'Planvital'),
    ('Habitat', 'Hábitat'),
    ('Capital', 'Capital'),
    ('Cuprum', 'Cuprum'),
    ('Provida', 'Provida'),
]

_ISAPRE_CHOICES = [
    ('', '— Seleccione ISAPRE —'),
    ('Banmedica', 'Banmédica'),
    ('Colmena', 'Colmena'),
    ('Consalud', 'Consalud'),
    ('CruzBlanca', 'Cruz Blanca'),
    ('Esencial', 'Esencial'),
    ('NuevaMasvida', 'Nueva Masvida'),
    ('VidasTres', 'Vida Tres'),
]


class EmpleadoForm(BootstrapMixin, forms.ModelForm):
    # Non-model switch: True = Fonasa, False = ISAPRE
    usa_fonasa = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'role': 'switch', 'id': 'id_usa_fonasa'}),
        label='Fonasa',
    )

    class Meta:
        model = Empleado
        fields = [
            'nombre_completo', 'rut', 'fecha_nacimiento', 'email', 'telefono',
            'cargo', 'fecha_ingreso', 'centro_costo', 'jornada', 'forma_pago',
            'dias_trabajados',
            'afecto_leyes_sociales', 'afecto_seguro_cesantia', 'afecto_impuesto_unico',
            'nombre_afp', 'comision_afp',
            'nombre_isapre', 'valor_plan_isapre_uf',
            'dias_ausencia_default', 'dias_licencia_default', 'horas_atrasos_default',
        ]
        widgets = {
            'fecha_nacimiento': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'fecha_ingreso': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'nombre_afp': forms.Select(choices=_AFP_CHOICES),
            'nombre_isapre': forms.Select(choices=_ISAPRE_CHOICES),
        }
        labels = {
            'nombre_completo': 'Nombre completo',
            'rut': 'RUT',
            'fecha_nacimiento': 'Fecha de nacimiento',
            'email': 'Email',
            'telefono': 'Teléfono',
            'cargo': 'Cargo',
            'fecha_ingreso': 'Fecha de ingreso',
            'centro_costo': 'Centro de costo',
            'jornada': 'Jornada',
            'forma_pago': 'Forma de pago',
            'dias_trabajados': 'Días trabajados (contractual)',
            'afecto_leyes_sociales': 'Afecto a leyes sociales',
            'afecto_seguro_cesantia': 'Afecto a seguro de cesantía',
            'afecto_impuesto_unico': 'Afecto a impuesto único',
            'nombre_afp': 'AFP',
            'comision_afp': 'Comisión AFP (%)',
            'nombre_isapre': 'ISAPRE',
            'valor_plan_isapre_uf': 'Valor plan mensual (UF)',
            'dias_ausencia_default': 'Días de ausencia (default)',
            'dias_licencia_default': 'Días de licencia (default)',
            'horas_atrasos_default': 'Horas de atrasos (default)',
        }
        help_texts = {
            'rut': 'Formato: 12.345.678-9 o 12345678-9',
            'comision_afp': 'Ej: 1.3 para 1.3%.',
            'valor_plan_isapre_uf': 'Valor mensual del plan en UF.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Initialise the switch from the instance when editing
        if self.instance and self.instance.pk:
            self.fields['usa_fonasa'].initial = not self.instance.tiene_isapre

    def clean(self):
        cleaned = super().clean()
        usa_fonasa = cleaned.get('usa_fonasa')
        if usa_fonasa:
            cleaned['nombre_isapre'] = ''
            cleaned['valor_plan_isapre_uf'] = 0
        else:
            if not cleaned.get('nombre_isapre'):
                self.add_error('nombre_isapre', 'Seleccione una ISAPRE.')
            if not cleaned.get('valor_plan_isapre_uf'):
                self.add_error('valor_plan_isapre_uf', 'Ingrese el valor mensual del plan en UF.')
        return cleaned

    def clean_rut(self):
        rut = self.cleaned_data.get('rut', '').strip()
        validate_rut(rut)
        # Normalize to uppercase (for K)
        clean = rut.replace('.', '').replace('-', '').upper()
        formatted = f"{clean[:-1]}-{clean[-1]}"
        return formatted

    def clean_comision_afp(self):
        value = self.cleaned_data.get('comision_afp')
        if value is None:
            return value
        # Input is percentage (e.g. 1.3), store as decimal (0.013)
        # But our model stores it already as fraction e.g. 0.0130
        # Keep consistent: if user enters 1.3, convert to 0.013
        if value > 1:
            return value / 100
        return value


class PeriodoUFForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = PeriodoUF
        fields = ['mes', 'anio', 'valor']
        labels = {
            'mes': 'Mes',
            'anio': 'Año',
            'valor': 'Valor UF (en pesos)',
        }
        widgets = {
            'mes': forms.Select(choices=[(i, f'{i:02d}') for i in range(1, 13)]),
        }


_MES_CHOICES = [(i, f'{i:02d}') for i in range(1, 13)]

_LIQUIDACION_LABELS = {
    'empleado': 'Empleado',
    'mes': 'Mes',
    'anio': 'Año',
    'dias_ausencia': 'Días de ausencia',
    'dias_licencia': 'Días de licencia médica',
    'horas_atrasos': 'Horas de atrasos',
    'sueldo_base': 'Sueldo base ($)',
    'gratificacion_legal': 'Gratificación legal ($)',
}


class LiquidacionForm(BootstrapMixin, forms.ModelForm):
    """Creation form — includes empleado/mes/anio and optional UF entry."""
    from decimal import Decimal as _D
    valor_uf_input = forms.DecimalField(
        required=False,
        max_digits=10,
        decimal_places=2,
        label='Valor UF del período ($)',
        help_text='Requerido solo si no hay valor UF registrado para el mes/año seleccionado.',
        min_value=_D('1'),
    )

    class Meta:
        model = Liquidacion
        fields = [
            'empleado', 'mes', 'anio',
            'dias_ausencia', 'dias_licencia', 'horas_atrasos',
            'sueldo_base',
        ]
        widgets = {'mes': forms.Select(choices=_MES_CHOICES)}
        labels = _LIQUIDACION_LABELS

    def clean(self):
        cleaned = super().clean()
        empleado = cleaned.get('empleado')
        mes = cleaned.get('mes')
        anio = cleaned.get('anio')
        if empleado and mes and anio:
            qs = Liquidacion.objects.filter(empleado=empleado, mes=mes, anio=anio)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError(
                    f'Ya existe una liquidación para {empleado.nombre_completo} en {mes:02d}/{anio}.'
                )
        return cleaned


class LiquidacionUpdateForm(BootstrapMixin, forms.ModelForm):
    """Update form — empleado/mes/anio are read-only after creation."""

    class Meta:
        model = Liquidacion
        fields = [
            'dias_ausencia', 'dias_licencia', 'horas_atrasos',
            'sueldo_base',
        ]
        labels = _LIQUIDACION_LABELS


class LiquidacionItemForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = LiquidacionItem
        fields = ['tipo', 'concepto', 'monto']
        labels = {
            'tipo': 'Tipo',
            'concepto': 'Concepto',
            'monto': 'Monto ($)',
        }


LiquidacionItemFormSet = forms.inlineformset_factory(
    Liquidacion,
    LiquidacionItem,
    form=LiquidacionItemForm,
    extra=0,
    can_delete=True,
)


class ConfiguracionEmpresaForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = ConfiguracionEmpresa
        fields = ['razon_social', 'rut_empresa', 'direccion', 'giro', 'telefono', 'logo']
        labels = {
            'razon_social': 'Razón social',
            'rut_empresa': 'RUT empresa',
            'direccion': 'Dirección',
            'giro': 'Giro',
            'telefono': 'Teléfono',
            'logo': 'Logo empresa (PNG/JPG)',
        }


class ParametrosLegalesForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = ParametrosLegales
        fields = ['imm_mensual', 'tope_imponible_uf', 'vigente_desde']
        widgets = {
            'vigente_desde': forms.DateInput(attrs={'type': 'date'}),
        }
        labels = {
            'imm_mensual': 'IMM mensual vigente ($)',
            'tope_imponible_uf': 'Tope imponible AFP/ISAPRE (UF)',
            'vigente_desde': 'Vigente desde',
        }


TramosImpuestoFormSet = forms.modelformset_factory(
    TramosImpuesto,
    fields=['desde_clp', 'hasta_clp', 'factor', 'cantidad_a_rebajar'],
    extra=0,
    can_delete=False,
)


class TramosImpuestoPeriodoForm(forms.Form):
    MESES = [
        (1, 'Enero'), (2, 'Febrero'), (3, 'Marzo'), (4, 'Abril'),
        (5, 'Mayo'), (6, 'Junio'), (7, 'Julio'), (8, 'Agosto'),
        (9, 'Septiembre'), (10, 'Octubre'), (11, 'Noviembre'), (12, 'Diciembre'),
    ]
    mes = forms.ChoiceField(choices=MESES, label='Mes')
    anio = forms.IntegerField(
        min_value=2020, max_value=2099, label='Año',
        widget=forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'style': 'width:90px'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['mes'].widget.attrs.update({'class': 'form-select form-select-sm', 'style': 'width:130px'})


class ValorUTMForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = ValorUTM
        fields = ['mes', 'anio', 'valor']
        labels = {
            'mes': 'Mes',
            'anio': 'Año',
            'valor': 'Valor UTM (en pesos)',
        }
        widgets = {
            'mes': forms.Select(choices=[(i, f'{i:02d}') for i in range(1, 13)]),
        }

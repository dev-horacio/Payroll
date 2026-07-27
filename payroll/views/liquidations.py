from decimal import Decimal
from datetime import date

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.urls import reverse_lazy

from payroll.forms import LiquidacionForm, LiquidacionUpdateForm, LiquidacionItemFormSet
from payroll.models import (
    Liquidacion, LiquidacionItem, PeriodoUF, ParametrosLegales, TramosImpuesto, Empleado
)
from payroll.services.calculator import (
    CalculatorInput, TramoImpuesto as CalcTramo, calcular_liquidacion,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _d(v):
    return Decimal(str(v))


def _build_calculator_input(liq, periodo_uf, params, tramos, items_hi, items_ni, items_dc):
    emp = liq.empleado
    return CalculatorInput(
        sueldo_base=_d(liq.sueldo_base),
        otros_haberes=[(i.concepto, _d(i.monto)) for i in items_hi],
        otros_no_imponibles=[(i.concepto, _d(i.monto)) for i in items_ni],
        otros_descuentos=[(i.concepto, _d(i.monto)) for i in items_dc],
        dias_trabajados=emp.dias_trabajados,
        dias_ausencia=liq.dias_ausencia,
        dias_licencia=liq.dias_licencia,
        horas_atrasos=_d(liq.horas_atrasos),
        comision_afp=_d(emp.comision_afp),
        afecto_seguro_cesantia=emp.afecto_seguro_cesantia,
        valor_plan_isapre_uf=_d(emp.valor_plan_isapre_uf),
        valor_uf=_d(periodo_uf.valor),
        imm_mensual=_d(params.imm_mensual),
        tope_imponible_uf=_d(params.tope_imponible_uf),
        tramos_impuesto=[
            CalcTramo(
                desde_clp=_d(t.desde_clp),
                hasta_clp=_d(t.hasta_clp) if t.hasta_clp else None,
                factor=_d(t.factor),
                cantidad_a_rebajar=_d(t.cantidad_a_rebajar),
            )
            for t in tramos
        ],
        afecto_impuesto_unico=emp.afecto_impuesto_unico,
        afecto_leyes_sociales=emp.afecto_leyes_sociales,
    )


def _apply_result(liq, result):
    liq.sueldo_base_ajustado = result.sueldo_base_ajustado
    liq.descuento_ausencias = result.descuento_ausencias
    liq.descuento_licencias = result.descuento_licencias
    liq.descuento_atrasos = result.descuento_atrasos
    liq.gratificacion_legal = result.gratificacion_legal
    liq.base_imponible = result.base_imponible
    liq.base_afecta = result.base_afecta
    liq.tope_imponible_pesos = result.tope_imponible_pesos
    liq.renta_tributable = result.renta_tributable
    liq.descuento_afp = result.descuento_afp
    liq.descuento_fondo_salud = result.descuento_fondo_salud
    liq.descuento_adicional_isapre = result.descuento_adicional_isapre
    liq.descuento_cesantia = result.descuento_cesantia
    liq.descuento_impuesto_renta = result.descuento_impuesto_renta
    liq.total_haberes_no_imponibles = result.total_haberes_no_imponibles
    liq.total_bruto = result.total_bruto
    liq.sueldo_liquido = result.sueldo_liquido


def _run_calculator(request, liq):
    """Run the calculator on a saved liquidacion and persist results. Returns True on success."""
    periodo_uf = liq.periodo_uf
    params = ParametrosLegales.get_vigente()
    tramos = list(TramosImpuesto.objects.filter(mes=liq.mes, anio=liq.anio).order_by('desde_clp'))
    if not params or not tramos:
        messages.warning(
            request,
            f'Faltan parámetros legales o tramos de impuesto para {liq.mes:02d}/{liq.anio}. '
            'Configurar en Configuración → Tramos Impuesto.',
        )
        return False
    items_hi = liq.items.filter(tipo=LiquidacionItem.Tipo.HABER)
    items_ni = liq.items.filter(tipo=LiquidacionItem.Tipo.NO_IMPONIBLE)
    items_dc = liq.items.filter(tipo=LiquidacionItem.Tipo.DESCUENTO)
    calc_input = _build_calculator_input(liq, periodo_uf, params, tramos, items_hi, items_ni, items_dc)
    result = calcular_liquidacion(calc_input)
    _apply_result(liq, result)
    if result.sueldo_base_ajustado < _d(params.imm_mensual):
        messages.warning(
            request,
            f'El sueldo base ajustado (${result.sueldo_base_ajustado:,.0f}) '
            f'es inferior al IMM vigente (${params.imm_mensual:,.0f}).',
        )
    liq.save()
    return True


# ── Views ─────────────────────────────────────────────────────────────────────

class LiquidacionListView(LoginRequiredMixin, ListView):
    model = Liquidacion
    template_name = 'payroll/liquidations/list.html'
    context_object_name = 'liquidaciones'
    paginate_by = 20

    def get_queryset(self):
        qs = Liquidacion.objects.select_related('empleado').order_by('-anio', '-mes', 'empleado__nombre_completo')
        mes = self.request.GET.get('mes')
        anio = self.request.GET.get('anio')
        estado = self.request.GET.get('estado')
        emp_pk = self.request.GET.get('empleado')
        if mes:
            qs = qs.filter(mes=int(mes))
        if anio:
            qs = qs.filter(anio=int(anio))
        if estado:
            qs = qs.filter(estado=estado)
        if emp_pk:
            qs = qs.filter(empleado_id=emp_pk)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['filter_mes'] = self.request.GET.get('mes', '')
        ctx['filter_anio'] = self.request.GET.get('anio', '')
        ctx['filter_estado'] = self.request.GET.get('estado', '')
        ctx['estados'] = Liquidacion.Estado.choices
        today = date.today()
        ctx['anio_actual'] = today.year
        ctx['mes_actual'] = today.month
        return ctx


class LiquidacionDetailView(LoginRequiredMixin, DetailView):
    model = Liquidacion
    template_name = 'payroll/liquidations/detail.html'
    context_object_name = 'liquidacion'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['descuento_atrasos'] = self.object.sueldo_base_ajustado - self.object.sueldo_base
        ctx['items_haberes'] = self.object.items.filter(tipo=LiquidacionItem.Tipo.HABER)
        ctx['items_no_imponibles'] = self.object.items.filter(tipo=LiquidacionItem.Tipo.NO_IMPONIBLE)
        ctx['items_descuentos'] = self.object.items.filter(tipo=LiquidacionItem.Tipo.DESCUENTO)
        ctx['email_logs'] = self.object.email_logs.all()
        return ctx


class LiquidacionCreateView(LoginRequiredMixin, CreateView):
    model = Liquidacion
    form_class = LiquidacionForm
    template_name = 'payroll/liquidations/form.html'

    def get_initial(self):
        initial = super().get_initial()
        today = date.today()
        initial['mes'] = today.month
        initial['anio'] = today.year
        emp_pk = self.request.GET.get('empleado')
        if emp_pk:
            try:
                emp = Empleado.objects.get(pk=emp_pk, activo=True)
                initial['empleado'] = emp.pk
                initial['dias_ausencia'] = emp.dias_ausencia_default
                initial['dias_licencia'] = emp.dias_licencia_default
                initial['horas_atrasos'] = emp.horas_atrasos_default
            except Empleado.DoesNotExist:
                pass
        return initial

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['item_formset'] = (
            LiquidacionItemFormSet(self.request.POST, prefix='items')
            if self.request.POST
            else LiquidacionItemFormSet(prefix='items')
        )
        ctx['is_create'] = True
        ctx['titulo'] = 'Nueva Liquidación'
        return ctx

    def form_valid(self, form):
        mes = form.cleaned_data['mes']
        anio = form.cleaned_data['anio']

        # Resolve or create PeriodoUF
        periodo_uf = PeriodoUF.get_for_period(mes, anio)
        valor_uf_input = form.cleaned_data.get('valor_uf_input')
        if periodo_uf is None:
            if not valor_uf_input:
                form.add_error(
                    'valor_uf_input',
                    f'No hay valor UF registrado para {mes:02d}/{anio}. Ingrese el valor UF del período.',
                )
                return self.form_invalid(form)
            periodo_uf = PeriodoUF.objects.create(mes=mes, anio=anio, valor=valor_uf_input)

        item_formset = LiquidacionItemFormSet(self.request.POST, prefix='items')
        if not item_formset.is_valid():
            for i, form_errors in enumerate(item_formset.errors):
                if form_errors:
                    messages.error(self.request, f'Error en ítem {i}: {form_errors}')
            non_form = item_formset.non_form_errors()
            if non_form:
                messages.error(self.request, f'Error en ítems: {non_form}')
            if not any(item_formset.errors) and not non_form:
                messages.warning(self.request, 'Error al procesar los ítems de la liquidación.')
            return self.form_invalid(form)

        liq = form.save(commit=False)
        liq.periodo_uf = periodo_uf
        liq.save()

        item_formset.instance = liq
        item_formset.save()

        _run_calculator(self.request, liq)
        messages.success(self.request, 'Liquidación creada correctamente.')
        return redirect('payroll:liquidation-detail', pk=liq.pk)


class LiquidacionUpdateView(LoginRequiredMixin, UpdateView):
    model = Liquidacion
    form_class = LiquidacionUpdateForm
    template_name = 'payroll/liquidations/form.html'

    def dispatch(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.es_enviada:
            messages.error(request, 'No se puede editar una liquidación en estado Enviada.')
            return redirect('payroll:liquidation-detail', pk=obj.pk)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['item_formset'] = (
            LiquidacionItemFormSet(self.request.POST, instance=self.object, prefix='items')
            if self.request.POST
            else LiquidacionItemFormSet(instance=self.object, prefix='items')
        )
        ctx['is_create'] = False
        ctx['titulo'] = f'Editar Liquidación — {self.object.empleado.nombre_completo}'
        return ctx

    def form_valid(self, form):
        item_formset = LiquidacionItemFormSet(
            self.request.POST, instance=self.object, prefix='items'
        )
        if not item_formset.is_valid():
            for i, form_errors in enumerate(item_formset.errors):
                if form_errors:
                    messages.error(self.request, f'Error en ítem {i}: {form_errors}')
            non_form = item_formset.non_form_errors()
            if non_form:
                messages.error(self.request, f'Error en formulario de ítems: {non_form}')
            return self.form_invalid(form)

        liq = form.save()
        item_formset.save()
        _run_calculator(self.request, liq)
        messages.success(self.request, 'Liquidación actualizada correctamente.')
        return redirect('payroll:liquidation-detail', pk=liq.pk)


@login_required
def liquidation_pdf(request, pk):
    from django.http import FileResponse, HttpResponse
    from payroll.models import ConfiguracionEmpresa
    from payroll.services.document import DocumentInput, generar_pdf_liquidacion, DocumentGenerationError

    liq = get_object_or_404(Liquidacion, pk=pk)
    emp = liq.empleado
    config = ConfiguracionEmpresa.get_config()

    items_ni = [(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.NO_IMPONIBLE)]
    items_dc = [(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.DESCUENTO)]

    doc_input = DocumentInput(
        razon_social=config.razon_social or 'Empresa',
        rut_empresa=config.rut_empresa or '',
        direccion=config.direccion or '',
        giro=config.giro or '',
        telefono=config.telefono or '',
        nombre_completo=emp.nombre_completo,
        rut=emp.rut,
        cargo=emp.cargo,
        fecha_ingreso=emp.fecha_ingreso,
        jornada=emp.jornada,
        nombre_afp=emp.nombre_afp,
        forma_pago=emp.forma_pago,
        mes=liq.mes,
        anio=liq.anio,
        valor_uf=_d(liq.periodo_uf.valor),
        dias_trabajados=emp.dias_trabajados,
        dias_ausencia=liq.dias_ausencia,
        dias_licencia=liq.dias_licencia,
        horas_atrasos=_d(liq.horas_atrasos),
        sueldo_base=_d(liq.sueldo_base),
        sueldo_base_ajustado=_d(liq.sueldo_base_ajustado),
        descuento_ausencias=_d(liq.descuento_ausencias),
        descuento_licencias=_d(liq.descuento_licencias),
        descuento_atrasos=_d(liq.descuento_atrasos),
        gratificacion_legal=_d(liq.gratificacion_legal),
        otros_haberes=[(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.HABER)],
        otros_no_imponibles=items_ni,
        base_imponible=_d(liq.base_imponible),
        tope_imponible_pesos=_d(liq.tope_imponible_pesos),
        base_afecta=_d(liq.base_afecta),
        renta_tributable=_d(liq.renta_tributable),
        descuento_afp=_d(liq.descuento_afp),
        comision_afp=_d(emp.comision_afp),
        descuento_fondo_salud=_d(liq.descuento_fondo_salud),
        descuento_adicional_isapre=_d(liq.descuento_adicional_isapre),
        descuento_cesantia=_d(liq.descuento_cesantia),
        descuento_impuesto_renta=_d(liq.descuento_impuesto_renta),
        otros_descuentos=items_dc,
        total_bruto=_d(liq.total_bruto),
        sueldo_liquido=_d(liq.sueldo_liquido),
        logo_path=config.logo.path if config.logo else None,
    )

    try:
        pdf_bytes = generar_pdf_liquidacion(doc_input)
    except DocumentGenerationError as exc:
        messages.error(request, f'Error generando PDF: {exc}')
        return redirect('payroll:liquidation-detail', pk=pk)

    rut_clean = emp.rut.replace('.', '').replace('-', '')
    filename = f"liquidacion_{rut_clean}_{liq.anio}{liq.mes:02d}.pdf"

    from io import BytesIO
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@login_required
def liquidation_send(request, pk):
    from payroll.models import ConfiguracionEmpresa, EmailLog
    from payroll.services.document import DocumentInput, generar_pdf_liquidacion, DocumentGenerationError
    from payroll.services.mailer import enviar_liquidacion

    if request.method != 'POST':
        return redirect('payroll:liquidation-detail', pk=pk)

    liq = get_object_or_404(Liquidacion, pk=pk)
    emp = liq.empleado

    if not emp.email:
        messages.error(request, f'El empleado {emp.nombre_completo} no tiene email registrado.')
        return redirect('payroll:liquidation-detail', pk=pk)

    if liq.es_enviada:
        messages.warning(request, 'Esta liquidación ya fue enviada.')
        return redirect('payroll:liquidation-detail', pk=pk)

    # Build PDF
    config = ConfiguracionEmpresa.get_config()
    items_ni = [(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.NO_IMPONIBLE)]
    items_dc = [(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.DESCUENTO)]

    doc_input = DocumentInput(
        razon_social=config.razon_social or 'Empresa',
        rut_empresa=config.rut_empresa or '',
        direccion=config.direccion or '',
        giro=config.giro or '',
        telefono=config.telefono or '',
        nombre_completo=emp.nombre_completo,
        rut=emp.rut,
        cargo=emp.cargo,
        fecha_ingreso=emp.fecha_ingreso,
        jornada=emp.jornada,
        nombre_afp=emp.nombre_afp,
        forma_pago=emp.forma_pago,
        mes=liq.mes,
        anio=liq.anio,
        valor_uf=_d(liq.periodo_uf.valor),
        dias_trabajados=emp.dias_trabajados,
        dias_ausencia=liq.dias_ausencia,
        dias_licencia=liq.dias_licencia,
        horas_atrasos=_d(liq.horas_atrasos),
        sueldo_base=_d(liq.sueldo_base),
        sueldo_base_ajustado=_d(liq.sueldo_base_ajustado),
        descuento_ausencias=_d(liq.descuento_ausencias),
        descuento_licencias=_d(liq.descuento_licencias),
        descuento_atrasos=_d(liq.descuento_atrasos),
        gratificacion_legal=_d(liq.gratificacion_legal),
        otros_haberes=[(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.HABER)],
        otros_no_imponibles=items_ni,
        base_imponible=_d(liq.base_imponible),
        tope_imponible_pesos=_d(liq.tope_imponible_pesos),
        base_afecta=_d(liq.base_afecta),
        renta_tributable=_d(liq.renta_tributable),
        descuento_afp=_d(liq.descuento_afp),
        comision_afp=_d(emp.comision_afp),
        descuento_fondo_salud=_d(liq.descuento_fondo_salud),
        descuento_adicional_isapre=_d(liq.descuento_adicional_isapre),
        descuento_cesantia=_d(liq.descuento_cesantia),
        descuento_impuesto_renta=_d(liq.descuento_impuesto_renta),
        otros_descuentos=items_dc,
        total_bruto=_d(liq.total_bruto),
        sueldo_liquido=_d(liq.sueldo_liquido),
        logo_path=config.logo.path if config.logo else None,
    )

    try:
        pdf_bytes = generar_pdf_liquidacion(doc_input)
    except DocumentGenerationError as exc:
        messages.error(request, f'Error generando PDF: {exc}')
        return redirect('payroll:liquidation-detail', pk=pk)

    rut_clean = emp.rut.replace('.', '').replace('-', '')
    filename = f"liquidacion_{rut_clean}_{liq.anio}{liq.mes:02d}.pdf"

    # Send email
    result = enviar_liquidacion(
        pdf_bytes=pdf_bytes,
        filename=filename,
        email_destino=emp.email,
        nombre_empleado=emp.nombre_completo,
        periodo_label=liq.periodo_label,
        liquidacion_id=liq.pk,
    )

    # Log the attempt
    EmailLog.objects.create(
        liquidacion=liq,
        estado=EmailLog.Estado.EXITOSO if result.exitoso else EmailLog.Estado.FALLIDO,
        motivo_falla=result.motivo_falla,
        email_destino=emp.email,
        enviado_por=request.user,
    )

    if result.exitoso:
        liq.marcar_enviada()
        messages.success(
            request,
            f'Liquidación enviada correctamente a {emp.email}.',
        )
    else:
        messages.error(
            request,
            f'Error al enviar el email: {result.motivo_falla}',
        )

    return redirect('payroll:liquidation-detail', pk=pk)

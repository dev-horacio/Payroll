from datetime import date

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect
from django.urls import reverse
from django.views import View

from payroll.forms import (
    ConfiguracionEmpresaForm,
    ParametrosLegalesForm,
    TramosImpuestoFormSet,
    TramosImpuestoPeriodoForm,
    PeriodoUFForm,
    ValorUTMForm,
)
from payroll.models import (
    ConfiguracionEmpresa,
    ParametrosLegales,
    TramosImpuesto,
    PeriodoUF,
    ValorUTM,
)


def _tramos_periodo(request):
    """Resolve mes/anio for the tramos tab from GET/POST params, defaulting to current month."""
    today = date.today()
    try:
        mes = int(request.GET.get('tramos_mes') or request.POST.get('tramos_mes') or today.month)
        anio = int(request.GET.get('tramos_anio') or request.POST.get('tramos_anio') or today.year)
    except (ValueError, TypeError):
        mes, anio = today.month, today.year
    return mes, anio


class SettingsIndexView(LoginRequiredMixin, View):
    template_name = 'payroll/settings/index.html'

    def _ctx(self, request, **overrides):
        params_vigente = ParametrosLegales.get_vigente()
        params_initial = {'vigente_desde': date.today()}
        if params_vigente:
            params_initial['imm_mensual'] = params_vigente.imm_mensual
            params_initial['tope_imponible_uf'] = params_vigente.tope_imponible_uf

        tramos_mes, tramos_anio = _tramos_periodo(request)
        qs_tramos = TramosImpuesto.get_for_period(tramos_mes, tramos_anio)

        ctx = {
            'empresa_form': ConfiguracionEmpresaForm(instance=ConfiguracionEmpresa.get_config()),
            'params_form': ParametrosLegalesForm(initial=params_initial),
            'params_vigente': params_vigente,
            'params_list': ParametrosLegales.objects.all()[:10],
            'tramos_formset': TramosImpuestoFormSet(queryset=qs_tramos),
            'tramos_periodo_form': TramosImpuestoPeriodoForm(initial={'mes': tramos_mes, 'anio': tramos_anio}),
            'tramos_mes': tramos_mes,
            'tramos_anio': tramos_anio,
            'tramos_periodo_label': f"{tramos_mes:02d}/{tramos_anio}",
            'tramos_periodos': list(TramosImpuesto.periodos_disponibles()),
            'periodos': PeriodoUF.objects.all()[:24],
            'periodo_form': PeriodoUFForm(),
            'utm_valores': ValorUTM.objects.all()[:24],
            'utm_form': ValorUTMForm(),
            'active_tab': 'empresa',
        }
        ctx.update(overrides)
        return ctx

    def get(self, request):
        tab = request.GET.get('tab', 'empresa')
        return render(request, self.template_name, self._ctx(request, active_tab=tab))

    def post(self, request):
        action = request.POST.get('action', '')

        if action == 'empresa':
            form = ConfiguracionEmpresaForm(
                request.POST, request.FILES, instance=ConfiguracionEmpresa.get_config()
            )
            if form.is_valid():
                form.save()
                messages.success(request, 'Configuración de empresa guardada.')
                return redirect(reverse('payroll:settings-index') + '?tab=empresa')
            return render(request, self.template_name,
                          self._ctx(request, empresa_form=form, active_tab='empresa'))

        if action == 'params':
            form = ParametrosLegalesForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, 'Parámetros legales guardados.')
                return redirect(reverse('payroll:settings-index') + '?tab=params')
            return render(request, self.template_name,
                          self._ctx(request, params_form=form, active_tab='params'))

        if action == 'tramos':
            mes, anio = _tramos_periodo(request)
            qs_tramos = TramosImpuesto.get_for_period(mes, anio)
            formset = TramosImpuestoFormSet(request.POST, queryset=qs_tramos)
            if formset.is_valid():
                formset.save()
                messages.success(request, f'Tramos {mes:02d}/{anio} actualizados.')
                return redirect(
                    reverse('payroll:settings-index')
                    + f'?tab=tramos&tramos_mes={mes}&tramos_anio={anio}'
                )
            return render(request, self.template_name,
                          self._ctx(request, tramos_formset=formset, active_tab='tramos'))

        if action == 'copiar_tramos':
            mes, anio = _tramos_periodo(request)
            # Find previous month
            if mes == 1:
                prev_mes, prev_anio = 12, anio - 1
            else:
                prev_mes, prev_anio = mes - 1, anio
            origen = list(TramosImpuesto.get_for_period(prev_mes, prev_anio))
            if not origen:
                messages.error(
                    request,
                    f'No hay tramos registrados para {prev_mes:02d}/{prev_anio}. '
                    'Selecciona otro período de origen.',
                )
            else:
                TramosImpuesto.objects.filter(mes=mes, anio=anio).delete()
                TramosImpuesto.objects.bulk_create([
                    TramosImpuesto(
                        mes=mes, anio=anio,
                        desde_clp=t.desde_clp, hasta_clp=t.hasta_clp,
                        factor=t.factor, cantidad_a_rebajar=t.cantidad_a_rebajar,
                    )
                    for t in origen
                ])
                messages.success(
                    request,
                    f'Tramos copiados de {prev_mes:02d}/{prev_anio} a {mes:02d}/{anio}. '
                    'Puedes editarlos y guardar los cambios.',
                )
            return redirect(
                reverse('payroll:settings-index')
                + f'?tab=tramos&tramos_mes={mes}&tramos_anio={anio}'
            )

        if action == 'periodo_uf':
            form = PeriodoUFForm(request.POST)
            if form.is_valid():
                try:
                    form.save()
                    messages.success(request, 'Valor UF registrado.')
                except Exception:
                    messages.error(request, 'Ya existe un valor UF para ese período.')
                return redirect(reverse('payroll:settings-index') + '?tab=uf')
            return render(request, self.template_name,
                          self._ctx(request, periodo_form=form, active_tab='uf'))

        if action == 'valor_utm':
            form = ValorUTMForm(request.POST)
            if form.is_valid():
                try:
                    form.save()
                    messages.success(request, 'Valor UTM registrado.')
                except Exception:
                    messages.error(request, 'Ya existe un valor UTM para ese período.')
                return redirect(reverse('payroll:settings-index') + '?tab=utm')
            return render(request, self.template_name,
                          self._ctx(request, utm_form=form, active_tab='utm'))

        return redirect(reverse('payroll:settings-index'))


@login_required
def periodo_uf_delete(request, pk):
    """Delete a PeriodoUF record if no liquidaciones reference it."""
    if request.method != 'POST':
        return redirect(reverse('payroll:settings-index'))
    try:
        puf = PeriodoUF.objects.get(pk=pk)
        if puf.liquidaciones.exists():
            messages.error(request, 'No se puede eliminar: hay liquidaciones usando este período UF.')
        else:
            puf.delete()
            messages.success(request, f'Período UF {puf} eliminado.')
    except PeriodoUF.DoesNotExist:
        messages.error(request, 'Período UF no encontrado.')
    return redirect(reverse('payroll:settings-index') + '?tab=uf')


@login_required
def valor_utm_delete(request, pk):
    """Delete a ValorUTM record."""
    if request.method != 'POST':
        return redirect(reverse('payroll:settings-index'))
    try:
        utm = ValorUTM.objects.get(pk=pk)
        utm.delete()
        messages.success(request, f'Valor UTM {utm} eliminado.')
    except ValorUTM.DoesNotExist:
        messages.error(request, 'Valor UTM no encontrado.')
    return redirect(reverse('payroll:settings-index') + '?tab=utm')


# Legacy alias kept for URL compatibility
class PeriodoUFView(LoginRequiredMixin, View):
    def get(self, request):
        return redirect(reverse('payroll:settings-index') + '?tab=uf')

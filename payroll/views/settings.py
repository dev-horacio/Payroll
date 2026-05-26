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
    PeriodoUFForm,
)
from payroll.models import (
    ConfiguracionEmpresa,
    ParametrosLegales,
    TramosImpuesto,
    PeriodoUF,
)


class SettingsIndexView(LoginRequiredMixin, View):
    template_name = 'payroll/settings/index.html'

    def _ctx(self, **overrides):
        ctx = {
            'empresa_form': ConfiguracionEmpresaForm(instance=ConfiguracionEmpresa.get_config()),
            'params_form': ParametrosLegalesForm(),
            'params_list': ParametrosLegales.objects.all()[:10],
            'tramos_formset': TramosImpuestoFormSet(queryset=TramosImpuesto.objects.all()),
            'periodos': PeriodoUF.objects.all()[:24],
            'periodo_form': PeriodoUFForm(),
            'active_tab': 'empresa',
        }
        ctx.update(overrides)
        return ctx

    def get(self, request):
        tab = request.GET.get('tab', 'empresa')
        return render(request, self.template_name, self._ctx(active_tab=tab))

    def post(self, request):
        action = request.POST.get('action', '')

        if action == 'empresa':
            form = ConfiguracionEmpresaForm(
                request.POST, instance=ConfiguracionEmpresa.get_config()
            )
            if form.is_valid():
                form.save()
                messages.success(request, 'Configuración de empresa guardada.')
                return redirect(reverse('payroll:settings-index') + '?tab=empresa')
            return render(request, self.template_name,
                          self._ctx(empresa_form=form, active_tab='empresa'))

        if action == 'params':
            form = ParametrosLegalesForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, 'Parámetros legales guardados.')
                return redirect(reverse('payroll:settings-index') + '?tab=params')
            return render(request, self.template_name,
                          self._ctx(params_form=form, active_tab='params'))

        if action == 'tramos':
            formset = TramosImpuestoFormSet(
                request.POST, queryset=TramosImpuesto.objects.all()
            )
            if formset.is_valid():
                formset.save()
                messages.success(request, 'Tramos de impuesto actualizados.')
                return redirect(reverse('payroll:settings-index') + '?tab=tramos')
            return render(request, self.template_name,
                          self._ctx(tramos_formset=formset, active_tab='tramos'))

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
                          self._ctx(periodo_form=form, active_tab='uf'))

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


# Legacy alias kept for URL compatibility
class PeriodoUFView(LoginRequiredMixin, View):
    def get(self, request):
        return redirect(reverse('payroll:settings-index') + '?tab=uf')

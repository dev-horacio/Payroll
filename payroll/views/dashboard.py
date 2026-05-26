from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView
from django.utils import timezone

from payroll.models import Empleado, Liquidacion


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'payroll/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        now = timezone.now()
        mes_actual, anio_actual = now.month, now.year

        ctx['total_empleados_activos'] = Empleado.objects.active().count()
        ctx['liquidaciones_borrador'] = Liquidacion.objects.filter(
            mes=mes_actual, anio=anio_actual, estado=Liquidacion.Estado.BORRADOR
        ).count()
        ctx['liquidaciones_enviadas'] = Liquidacion.objects.filter(
            mes=mes_actual, anio=anio_actual, estado=Liquidacion.Estado.ENVIADA
        ).count()
        ctx['mes_actual'] = mes_actual
        ctx['anio_actual'] = anio_actual
        return ctx

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.urls import reverse_lazy

from payroll.models import Empleado
from payroll.forms import EmpleadoForm


class EmployeeListView(LoginRequiredMixin, ListView):
    template_name = 'payroll/employees/list.html'
    context_object_name = 'empleados'
    paginate_by = 25

    def get_queryset(self):
        if self.request.GET.get('mostrar_eliminados'):
            return Empleado.objects.inactive().order_by('nombre_completo')
        return Empleado.objects.active()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['mostrar_eliminados'] = bool(self.request.GET.get('mostrar_eliminados'))
        ctx['total_activos'] = Empleado.objects.active().count()
        ctx['total_inactivos'] = Empleado.objects.inactive().count()
        return ctx


class EmployeeDetailView(LoginRequiredMixin, DetailView):
    model = Empleado
    template_name = 'payroll/employees/detail.html'
    context_object_name = 'empleado'

    def get_queryset(self):
        # Allow viewing inactive employees too
        return Empleado.objects.all()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['liquidaciones'] = self.object.liquidaciones.select_related('periodo_uf').order_by('-anio', '-mes')
        ctx['comision_afp_formateada'] = self.object.comision_afp * 100
        return ctx


class EmployeeCreateView(LoginRequiredMixin, CreateView):
    model = Empleado
    form_class = EmpleadoForm
    template_name = 'payroll/employees/form.html'
    success_url = reverse_lazy('payroll:employee-list')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['titulo'] = 'Nuevo Empleado'
        ctx['boton'] = 'Crear Empleado'
        return ctx

    def form_valid(self, form):
        messages.success(self.request, f'Empleado "{form.instance.nombre_completo}" creado exitosamente.')
        return super().form_valid(form)


class EmployeeUpdateView(LoginRequiredMixin, UpdateView):
    model = Empleado
    form_class = EmpleadoForm
    template_name = 'payroll/employees/form.html'

    def get_queryset(self):
        return Empleado.objects.all()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['titulo'] = f'Editar: {self.object.nombre_completo}'
        ctx['boton'] = 'Guardar cambios'
        return ctx

    def get_success_url(self):
        return reverse_lazy('payroll:employee-detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        messages.success(self.request, 'Datos del empleado actualizados correctamente.')
        return super().form_valid(form)


@login_required
def employee_delete(request, pk):
    empleado = get_object_or_404(Empleado, pk=pk, activo=True)
    if request.method == 'POST':
        empleado.soft_delete()
        messages.success(request, f'Empleado "{empleado.nombre_completo}" eliminado del listado activo.')
        return redirect('payroll:employee-list')
    return redirect('payroll:employee-detail', pk=pk)


@login_required
def employee_reactivate(request, pk):
    empleado = get_object_or_404(Empleado, pk=pk, activo=False)
    if request.method == 'POST':
        empleado.reactivate()
        messages.success(request, f'Empleado "{empleado.nombre_completo}" reactivado exitosamente.')
        return redirect('payroll:employee-list')
    return redirect('payroll:employee-detail', pk=pk)

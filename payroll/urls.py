from django.urls import path
from .views import dashboard, employees, liquidations, send, settings as settings_views

app_name = 'payroll'

urlpatterns = [
    # Dashboard
    path('', dashboard.DashboardView.as_view(), name='dashboard'),

    # Employees
    path('empleados/', employees.EmployeeListView.as_view(), name='employee-list'),
    path('empleados/nuevo/', employees.EmployeeCreateView.as_view(), name='employee-create'),
    path('empleados/<int:pk>/', employees.EmployeeDetailView.as_view(), name='employee-detail'),
    path('empleados/<int:pk>/editar/', employees.EmployeeUpdateView.as_view(), name='employee-update'),
    path('empleados/<int:pk>/eliminar/', employees.employee_delete, name='employee-delete'),
    path('empleados/<int:pk>/reactivar/', employees.employee_reactivate, name='employee-reactivate'),

    # Liquidaciones
    path('liquidaciones/', liquidations.LiquidacionListView.as_view(), name='liquidation-list'),
    path('liquidaciones/nueva/', liquidations.LiquidacionCreateView.as_view(), name='liquidation-create'),
    path('liquidaciones/<int:pk>/', liquidations.LiquidacionDetailView.as_view(), name='liquidation-detail'),
    path('liquidaciones/<int:pk>/editar/', liquidations.LiquidacionUpdateView.as_view(), name='liquidation-update'),
    path('liquidaciones/<int:pk>/pdf/', liquidations.liquidation_pdf, name='liquidation-pdf'),
    path('liquidaciones/<int:pk>/enviar/', liquidations.liquidation_send, name='liquidation-send'),

    # Envío masivo
    path('envio/', send.BulkSendIndexView.as_view(), name='send-index'),
    path('envio/confirmar/', send.bulk_send_confirm, name='send-confirm'),
    path('envio/ejecutar/', send.bulk_send_execute, name='send-execute'),
    path('envio/progreso/', send.bulk_send_progress, name='send-progress'),
    path('envio/stream/', send.bulk_send_stream, name='send-stream'),
    path('envio/resultados/', send.bulk_send_results, name='send-results'),

    # Configuración
    path('configuracion/', settings_views.SettingsIndexView.as_view(), name='settings-index'),
    path('configuracion/uf/', settings_views.PeriodoUFView.as_view(), name='settings-periodo-uf'),
    path('configuracion/uf/<int:pk>/eliminar/', settings_views.periodo_uf_delete, name='settings-uf-delete'),
    path('configuracion/utm/<int:pk>/eliminar/', settings_views.valor_utm_delete, name='settings-utm-delete'),
]

from django.contrib import admin
from .models import (
    Empleado, PeriodoUF, Liquidacion, LiquidacionItem,
    EmailLog, ConfiguracionEmpresa, ParametrosLegales, TramosImpuesto,
)


@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    list_display = ['nombre_completo', 'rut', 'cargo', 'nombre_afp', 'activo']
    list_filter = ['activo', 'jornada', 'afecto_leyes_sociales']
    search_fields = ['nombre_completo', 'rut', 'cargo', 'email']
    readonly_fields = ['created_at', 'updated_at', 'fecha_eliminacion']


@admin.register(PeriodoUF)
class PeriodoUFAdmin(admin.ModelAdmin):
    list_display = ['anio', 'mes', 'valor']
    ordering = ['-anio', '-mes']


@admin.register(Liquidacion)
class LiquidacionAdmin(admin.ModelAdmin):
    list_display = ['empleado', 'mes', 'anio', 'sueldo_base', 'sueldo_liquido', 'estado']
    list_filter = ['estado', 'anio', 'mes']
    search_fields = ['empleado__nombre_completo', 'empleado__rut']
    readonly_fields = ['created_at', 'updated_at', 'fecha_envio']


@admin.register(LiquidacionItem)
class LiquidacionItemAdmin(admin.ModelAdmin):
    list_display = ['liquidacion', 'tipo', 'concepto', 'monto']
    list_filter = ['tipo']


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ['liquidacion', 'email_destino', 'estado', 'fecha_envio']
    list_filter = ['estado']
    readonly_fields = ['fecha_envio']


@admin.register(ConfiguracionEmpresa)
class ConfiguracionEmpresaAdmin(admin.ModelAdmin):
    list_display = ['razon_social', 'rut_empresa']


@admin.register(ParametrosLegales)
class ParametrosLegalesAdmin(admin.ModelAdmin):
    list_display = ['vigente_desde', 'imm_mensual', 'tope_imponible_uf']
    ordering = ['-vigente_desde']


@admin.register(TramosImpuesto)
class TramosImpuestoAdmin(admin.ModelAdmin):
    list_display = ['desde_utm', 'hasta_utm', 'factor', 'descuento_utm', 'utm_vigente']
    ordering = ['desde_utm']

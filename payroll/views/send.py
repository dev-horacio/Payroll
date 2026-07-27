import json
from datetime import date
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import redirect
from django.views.generic import TemplateView
from django.http import StreamingHttpResponse

from payroll.models import (
    Liquidacion, LiquidacionItem, EmailLog, ConfiguracionEmpresa,
)
from payroll.services.document import DocumentInput, generar_pdf_liquidacion, DocumentGenerationError
from payroll.services.mailer import enviar_liquidacion


def _d(v):
    return Decimal(str(v))


def _build_doc_input(liq):
    """Build DocumentInput from a Liquidacion instance."""
    emp = liq.empleado
    config = ConfiguracionEmpresa.get_config()
    items_hi = [(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.HABER)]
    items_ni = [(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.NO_IMPONIBLE)]
    items_dc = [(i.concepto, _d(i.monto)) for i in liq.items.filter(tipo=LiquidacionItem.Tipo.DESCUENTO)]
    return DocumentInput(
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
        otros_haberes=items_hi,
        otros_no_imponibles=items_ni,
        base_imponible=_d(liq.base_imponible),
        tope_imponible_pesos=_d(liq.tope_imponible_pesos),
        base_afecta=_d(liq.base_afecta),
        descuento_afp=_d(liq.descuento_afp),
        comision_afp=_d(emp.comision_afp),
        descuento_fondo_salud=_d(liq.descuento_fondo_salud),
        descuento_adicional_isapre=_d(liq.descuento_adicional_isapre),
        descuento_cesantia=_d(liq.descuento_cesantia),
        descuento_impuesto_renta=_d(liq.descuento_impuesto_renta),
        otros_descuentos=items_dc,
        renta_tributable=_d(liq.renta_tributable),
        total_bruto=_d(liq.total_bruto),
        sueldo_liquido=_d(liq.sueldo_liquido),
        logo_path=config.logo.path if config.logo else None,
    )


# ── Views ─────────────────────────────────────────────────────────────────────

class BulkSendIndexView(LoginRequiredMixin, TemplateView):
    template_name = 'payroll/send/index.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = date.today()
        ctx['mes_actual'] = today.month
        ctx['anio_actual'] = today.year
        return ctx


@login_required
def bulk_send_confirm(request):
    """Show which liquidaciones will be sent, skipped (no email), and already sent."""
    mes_str = request.GET.get('mes') or request.POST.get('mes', '')
    anio_str = request.GET.get('anio') or request.POST.get('anio', '')

    try:
        mes = int(mes_str)
        anio = int(anio_str)
    except (ValueError, TypeError):
        messages.error(request, 'Seleccione un mes y año válidos.')
        return redirect('payroll:send-index')

    qs = (
        Liquidacion.objects
        .select_related('empleado')
        .filter(mes=mes, anio=anio)
        .order_by('empleado__nombre_completo')
    )

    para_enviar = [l for l in qs if l.es_borrador and l.empleado.email]
    sin_email = [l for l in qs if l.es_borrador and not l.empleado.email]
    ya_enviadas = [l for l in qs if l.es_enviada]

    return _render(request, 'payroll/send/bulk_confirm.html', {
        'mes': mes,
        'anio': anio,
        'periodo_label': f"{mes:02d}/{anio}",
        'para_enviar': para_enviar,
        'sin_email': sin_email,
        'ya_enviadas': ya_enviadas,
    })


@login_required
def bulk_send_execute(request):
    """Store liquidacion IDs in session and redirect to progress page."""
    if request.method != 'POST':
        return redirect('payroll:send-index')

    mes_str = request.POST.get('mes', '')
    anio_str = request.POST.get('anio', '')

    try:
        mes = int(mes_str)
        anio = int(anio_str)
    except (ValueError, TypeError):
        messages.error(request, 'Período inválido.')
        return redirect('payroll:send-index')

    ids = list(
        Liquidacion.objects
        .filter(mes=mes, anio=anio, estado=Liquidacion.Estado.BORRADOR)
        .exclude(empleado__email='')
        .values_list('pk', flat=True)
        .order_by('empleado__nombre_completo')
    )

    if not ids:
        messages.warning(request, f'No hay liquidaciones Borrador con email para {mes:02d}/{anio}.')
        return redirect('payroll:send-confirm' + f'?mes={mes}&anio={anio}')

    request.session['bulk_send_ids'] = ids
    request.session['bulk_send_period'] = f"{mes:02d}/{anio}"
    request.session['bulk_send_results'] = []
    return redirect('payroll:send-progress')


@login_required
def bulk_send_progress(request):
    """Render the progress page; JS will open EventSource to bulk_send_stream."""
    ids = request.session.get('bulk_send_ids', [])
    period = request.session.get('bulk_send_period', '')
    if not ids:
        messages.warning(request, 'No hay envío en curso.')
        return redirect('payroll:send-index')
    return _render(request, 'payroll/send/bulk_progress.html', {
        'total': len(ids),
        'periodo_label': period,
    })


@login_required
def bulk_send_stream(request):
    """SSE endpoint — processes each liquidacion and streams progress events."""
    ids = list(request.session.get('bulk_send_ids', []))
    total = len(ids)
    user = request.user

    def event_generator():
        from django.utils import timezone

        results = []

        # Clear the session ID list immediately so any SSE reconnect or page
        # reload finds nothing to process and exits cleanly.
        # request.session['bulk_send_ids'] = []
        # request.session.save()
        print("revisar lista--> ", ids)
        for i, liq_id in enumerate(ids):
            try:
                # Atomic claim: flip BORRADOR → ENVIADA in a single UPDATE.
                # Only one concurrent stream wins; the other sees claimed=0 and skips.
                claimed = Liquidacion.objects.filter(
                    pk=liq_id,
                    estado=Liquidacion.Estado.BORRADOR,
                ).update(
                    estado=Liquidacion.Estado.ENVIADA,
                    fecha_envio=timezone.now(),
                )

                liq = (
                    Liquidacion.objects
                    .select_related('empleado', 'periodo_uf')
                    .get(pk=liq_id)
                )
                emp = liq.empleado


                # Build and send email (liq is already marked ENVIADA in DB)
                doc_input = _build_doc_input(liq)
                pdf_bytes = generar_pdf_liquidacion(doc_input)
                rut_clean = emp.rut.replace('.', '').replace('-', '')
                filename = f"liquidacion_{rut_clean}_{liq.anio}{liq.mes:02d}.pdf"

                result = enviar_liquidacion(
                    pdf_bytes=pdf_bytes,
                    filename=filename,
                    email_destino=emp.email,
                    nombre_empleado=emp.nombre_completo,
                    periodo_label=liq.periodo_label,
                    liquidacion_id=liq.pk,
                )

                EmailLog.objects.create(
                    liquidacion=liq,
                    estado=EmailLog.Estado.EXITOSO if result.exitoso else EmailLog.Estado.FALLIDO,
                    motivo_falla=result.motivo_falla,
                    email_destino=emp.email,
                    enviado_por=user,
                )

                if not result.exitoso:
                    # Revert to BORRADOR so the user can retry the failed send.
                    Liquidacion.objects.filter(pk=liq_id).update(
                        estado=Liquidacion.Estado.BORRADOR,
                        fecha_envio=None,
                    )

                event = {
                    'sent': i + 1,
                    'total': total,
                    'done': False,
                    'nombre': emp.nombre_completo,
                    'email': emp.email,
                    'exitoso': result.exitoso,
                    'omitido': False,
                    'motivo': result.motivo_falla,
                }

            except Exception as exc:
                # On unexpected error also revert the claim so the send is retryable.
                Liquidacion.objects.filter(
                    pk=liq_id,
                    estado=Liquidacion.Estado.ENVIADA,
                ).update(estado=Liquidacion.Estado.BORRADOR, fecha_envio=None)
                event = {
                    'sent': i + 1,
                    'total': total,
                    'done': False,
                    'nombre': f'Liquidación #{liq_id}',
                    'email': '',
                    'exitoso': False,
                    'omitido': False,
                    'motivo': str(exc),
                }

            results.append(event)

            print("mostrar resultado", results)
            print("mostrar event--->", event)
            yield f"data: {json.dumps(event)}\n\n"
        request.session['bulk_send_results'] = results
        request.session.save()

        yield f"data: {json.dumps({'done': True, 'sent': total, 'total': total})}\n\n"

    response = StreamingHttpResponse(event_generator(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


@login_required
def bulk_send_results(request):
    """Show the final summary after bulk send completes."""
    results = request.session.get('bulk_send_results', [])
    period = request.session.get('bulk_send_period', '')

    exitosos = [r for r in results if r.get('exitoso')]
    fallidos = [r for r in results if not r.get('exitoso') and not r.get('omitido')]
    omitidos = [r for r in results if r.get('omitido')]

    return _render(request, 'payroll/send/bulk_results.html', {
        'results': results,
        'exitosos': exitosos,
        'fallidos': fallidos,
        'omitidos': omitidos,
        'periodo_label': period,
        'total_enviados': len(exitosos),
        'total_fallidos': len(fallidos),
        'total_omitidos': len(omitidos),
    })


def _render(request, template, ctx):
    from django.shortcuts import render
    return render(request, template, ctx)

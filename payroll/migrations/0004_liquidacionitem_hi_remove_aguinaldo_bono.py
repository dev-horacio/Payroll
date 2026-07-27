from django.db import migrations, models


def convert_aguinaldo_bono(apps, schema_editor):
    """Migrate existing aguinaldo/bono values to LiquidacionItem rows."""
    Liquidacion = apps.get_model('payroll', 'Liquidacion')
    LiquidacionItem = apps.get_model('payroll', 'LiquidacionItem')
    from decimal import Decimal
    ZERO = Decimal('0')
    for liq in Liquidacion.objects.all():
        if liq.aguinaldo and liq.aguinaldo > ZERO:
            LiquidacionItem.objects.create(
                liquidacion=liq, tipo='HI', concepto='Aguinaldo', monto=liq.aguinaldo
            )
        if liq.bono and liq.bono > ZERO:
            LiquidacionItem.objects.create(
                liquidacion=liq, tipo='HI', concepto='Bono', monto=liq.bono
            )


class Migration(migrations.Migration):

    dependencies = [
        ('payroll', '0003_tramosimpuesto_clp_valorutm'),
    ]

    operations = [
        # 1. Add HI choice (alter field to accept new value)
        migrations.AlterField(
            model_name='liquidacionitem',
            name='tipo',
            field=models.CharField(
                choices=[
                    ('HI', 'Haber Imponible'),
                    ('NI', 'Haber No Imponible'),
                    ('DC', 'Descuento'),
                ],
                max_length=2,
            ),
        ),
        # 2. Data migration: create HI items from existing aguinaldo/bono
        migrations.RunPython(convert_aguinaldo_bono, migrations.RunPython.noop),
        # 3. Remove the now-redundant fields
        migrations.RemoveField(model_name='liquidacion', name='aguinaldo'),
        migrations.RemoveField(model_name='liquidacion', name='bono'),
    ]

from decimal import Decimal
from django.db import migrations, models


def _migrate_to_items(apps, schema_editor):
    Liquidacion = apps.get_model('payroll', 'Liquidacion')
    LiquidacionItem = apps.get_model('payroll', 'LiquidacionItem')
    ZERO = Decimal('0')
    for liq in Liquidacion.objects.all():
        colacion = liq.colacion or ZERO
        movilizacion = liq.movilizacion or ZERO
        if colacion > ZERO:
            if not LiquidacionItem.objects.filter(liquidacion=liq, tipo='NI', concepto='Colación').exists():
                LiquidacionItem.objects.create(liquidacion=liq, tipo='NI', concepto='Colación', monto=colacion)
        if movilizacion > ZERO:
            if not LiquidacionItem.objects.filter(liquidacion=liq, tipo='NI', concepto='Movilización').exists():
                LiquidacionItem.objects.create(liquidacion=liq, tipo='NI', concepto='Movilización', monto=movilizacion)


class Migration(migrations.Migration):

    dependencies = [
        ('payroll', '0004_liquidacionitem_hi_remove_aguinaldo_bono'),
    ]

    operations = [
        migrations.RunPython(_migrate_to_items, migrations.RunPython.noop),
        migrations.RemoveField(model_name='liquidacion', name='colacion'),
        migrations.RemoveField(model_name='liquidacion', name='movilizacion'),
    ]

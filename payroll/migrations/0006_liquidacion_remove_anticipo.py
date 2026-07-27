from decimal import Decimal
from django.db import migrations


def _migrate_anticipo_to_items(apps, schema_editor):
    Liquidacion = apps.get_model('payroll', 'Liquidacion')
    LiquidacionItem = apps.get_model('payroll', 'LiquidacionItem')
    ZERO = Decimal('0')
    for liq in Liquidacion.objects.all():
        anticipo = liq.anticipo or ZERO
        if anticipo > ZERO:
            if not LiquidacionItem.objects.filter(liquidacion=liq, tipo='DC', concepto='Anticipo').exists():
                LiquidacionItem.objects.create(liquidacion=liq, tipo='DC', concepto='Anticipo', monto=anticipo)


class Migration(migrations.Migration):

    dependencies = [
        ('payroll', '0005_liquidacion_remove_colacion_movilizacion'),
    ]

    operations = [
        migrations.RunPython(_migrate_anticipo_to_items, migrations.RunPython.noop),
        migrations.RemoveField(model_name='liquidacion', name='anticipo'),
    ]

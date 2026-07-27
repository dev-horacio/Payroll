from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('payroll', '0009_add_descuentos_ausencias_licencias_atrasos'),
    ]

    operations = [
        migrations.AddField(
            model_name='tramosimpuesto',
            name='mes',
            field=models.PositiveSmallIntegerField(default=7),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='tramosimpuesto',
            name='anio',
            field=models.PositiveSmallIntegerField(default=2026),
            preserve_default=False,
        ),
        migrations.AlterUniqueTogether(
            name='tramosimpuesto',
            unique_together={('mes', 'anio', 'desde_clp')},
        ),
        migrations.AlterModelOptions(
            name='tramosimpuesto',
            options={
                'ordering': ['-anio', '-mes', 'desde_clp'],
                'verbose_name': 'Tramo de Impuesto',
                'verbose_name_plural': 'Tramos de Impuesto',
            },
        ),
    ]

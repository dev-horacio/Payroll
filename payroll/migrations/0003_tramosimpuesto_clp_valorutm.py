from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('payroll', '0002_add_nombre_isapre'),
    ]

    operations = [
        # Replace UTM-based TramosImpuesto fields with CLP-based fields
        migrations.AddField(
            model_name='tramosimpuesto',
            name='desde_clp',
            field=models.DecimalField(decimal_places=2, max_digits=14, default=0),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='tramosimpuesto',
            name='hasta_clp',
            field=models.DecimalField(decimal_places=2, max_digits=14, null=True, blank=True),
        ),
        migrations.AddField(
            model_name='tramosimpuesto',
            name='cantidad_a_rebajar',
            field=models.DecimalField(decimal_places=2, max_digits=14, default=0),
        ),
        migrations.RemoveField(
            model_name='tramosimpuesto',
            name='desde_utm',
        ),
        migrations.RemoveField(
            model_name='tramosimpuesto',
            name='hasta_utm',
        ),
        migrations.RemoveField(
            model_name='tramosimpuesto',
            name='descuento_utm',
        ),
        migrations.RemoveField(
            model_name='tramosimpuesto',
            name='utm_vigente',
        ),
        migrations.AlterModelOptions(
            name='tramosimpuesto',
            options={
                'ordering': ['desde_clp'],
                'verbose_name': 'Tramo de Impuesto',
                'verbose_name_plural': 'Tramos de Impuesto',
            },
        ),
        # New ValorUTM model for monthly UTM tracking
        migrations.CreateModel(
            name='ValorUTM',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('mes', models.PositiveSmallIntegerField()),
                ('anio', models.PositiveSmallIntegerField()),
                ('valor', models.DecimalField(decimal_places=2, max_digits=10)),
            ],
            options={
                'verbose_name': 'Valor UTM por Período',
                'verbose_name_plural': 'Valores UTM por Período',
                'ordering': ['-anio', '-mes'],
                'unique_together': {('mes', 'anio')},
            },
        ),
    ]

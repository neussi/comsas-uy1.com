from django.db import migrations


def clean_em_dashes(apps, schema_editor):
    targets = [
        ('CofestiEdition', ['title', 'theme', 'slogan', 'description', 'location']),
        ('EventActivity', ['title', 'description', 'location']),
        ('CofestiSportTournament', ['title', 'rules_summary', 'location']),
        ('CofestiPicnic', ['theme', 'location', 'description']),
    ]
    for model_name, fields in targets:
        Model = apps.get_model('main', model_name)
        for obj in Model.objects.all():
            changed = False
            for f in fields:
                val = getattr(obj, f, None)
                if isinstance(val, str) and '—' in val:
                    new_val = val.replace(' — ', ', ').replace('—', ', ')
                    setattr(obj, f, new_val)
                    changed = True
            if changed:
                obj.save(update_fields=fields)


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0061_cofesticandidate_application_fee_and_more'),
    ]

    operations = [
        migrations.RunPython(clean_em_dashes, migrations.RunPython.noop),
    ]

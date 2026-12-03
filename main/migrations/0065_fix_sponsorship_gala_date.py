from datetime import date
from django.db import migrations


def fix_sponsorship_gala_date(apps, schema_editor):
    SponsorshipSession = apps.get_model('main', 'SponsorshipSession')
    CofestiEdition = apps.get_model('main', 'CofestiEdition')
    SponsorshipSession.objects.filter(is_active=True).update(end_date=date(2026, 12, 19))
    CofestiEdition.objects.filter(year=2026).update(end_date=date(2026, 12, 19))


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0064_mentor_role_and_capacities'),
    ]

    operations = [
        migrations.RunPython(fix_sponsorship_gala_date, migrations.RunPython.noop),
    ]

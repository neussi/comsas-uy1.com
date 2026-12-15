from datetime import date
from decimal import Decimal
from django.db import migrations


def feature_otaku_picnic_17dec(apps, schema_editor):
    CofestiEdition = apps.get_model('main', 'CofestiEdition')
    CofestiPicnic = apps.get_model('main', 'CofestiPicnic')
    edition = CofestiEdition.objects.filter(is_active=True).order_by('-year').first() or CofestiEdition.objects.order_by('-year').first()
    if not edition:
        return

    otaku = CofestiPicnic.objects.filter(edition=edition, theme__icontains='otaku').first()
    if otaku:
        otaku.theme = "Otaku Expérience"
        otaku.location = "Musée National du Cameroun, Yaoundé"
        otaku.picnic_date = date(2026, 12, 17)
        otaku.cinema_date = date(2026, 12, 17)
        otaku.price = Decimal('5000.00')
        otaku.max_places = max(otaku.max_places or 80, 100)
        otaku.is_active = True
        otaku.order = 0
        otaku.description = (
            "ÉVÉNEMENT PHARE DU JEUDI 17 DÉCEMBRE AU MUSÉE NATIONAL ! "
            "L'après-midi ultime des passionnés de manga, anime et pop-culture japonaise : "
            "blind-tests OST, quiz manga par équipes, défilé mini-cosplay, jeux & projection anime géante en plein air dès 19h00."
        )
        otaku.save()
    else:
        CofestiPicnic.objects.create(
            edition=edition,
            theme="Otaku Expérience",
            location="Musée National du Cameroun, Yaoundé",
            picnic_date=date(2026, 12, 17),
            cinema_date=date(2026, 12, 17),
            price=Decimal('5000.00'),
            max_places=100,
            is_active=True,
            order=0,
            description=(
                "ÉVÉNEMENT PHARE DU JEUDI 17 DÉCEMBRE AU MUSÉE NATIONAL ! "
                "L'après-midi ultime des passionnés de manga, anime et pop-culture japonaise : "
                "blind-tests OST, quiz manga par équipes, défilé mini-cosplay, jeux & projection anime géante en plein air dès 19h00."
            ),
        )


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0065_fix_sponsorship_gala_date'),
    ]

    operations = [
        migrations.RunPython(feature_otaku_picnic_17dec, migrations.RunPython.noop),
    ]

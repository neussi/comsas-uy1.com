from django.db import migrations
import datetime
from decimal import Decimal
from django.utils import timezone


def add_castings_and_delegate_activities(apps, schema_editor):
    Event = apps.get_model('main', 'Event')
    EventActivity = apps.get_model('main', 'EventActivity')

    cofesti_event = Event.objects.filter(title_fr__icontains='COFESTI 2026').first()
    if not cofesti_event:
        cofesti_event = Event.objects.create(
            title_fr="COFESTI 2026 — Festival Étudiant du Département d'Informatique",
            title_en="COFESTI 2026 — Computer Science Department Student Festival",
            description_fr="Programme officiel COFESTI 2026 (30 nov. — 19 déc. 2026).",
            description_en="Official COFESTI 2026 programme.",
            date_event=timezone.make_aware(datetime.datetime(2026, 11, 30, 12, 0)),
            registration_deadline=timezone.make_aware(datetime.datetime(2026, 12, 19, 18, 0)),
            location="Université de Yaoundé I — Restaurant U n°2 & Stade UY1",
            is_active=True,
            is_featured=True,
        )

    EventActivity.objects.update_or_create(
        slug='cofesti-castings-artistiques',
        defaults={
            'event': cofesti_event,
            'title': "Castings Artistiques — Chant, Danse, Ballet, Freestyle & Humour",
            'activity_type': 'individual',
            'description': (
                "Auditions officielles pour les prestations scéniques de la Grande Soirée de Parrainage & Gala du 19 décembre : "
                "Chant, Danse, Interprétation, Ballet, Freestyle, Humour et Sketchs (Solo ou Groupe). "
                "Les castings se déroulent du 30 novembre au 17 décembre 2026 de 16h00 à 18h00."
            ),
            'rules': (
                "1. Auditions ouvertes du 30 novembre au 17 décembre 2026, de 16h00 à 18h00.\n"
                "2. Disciplines : Chant, Danse, Ballet, Interprétation, Freestyle, Humour & Sketchs (en solo ou en groupe).\n"
                "3. Précisez votre nom de scène, le titre/thème de la prestation, la durée estimée et vos besoins matériels (micro, musique, accessoires)."
            ),
            'date_activity': timezone.make_aware(datetime.datetime(2026, 12, 17, 16, 0)),
            'location': "Campus UY1 & Restaurant Universitaire n°2",
            'price': Decimal('0.00'),
            'image': 'activities/cofesti_parrainage.jpg',
            'is_active': True,
        }
    )

    EventActivity.objects.update_or_create(
        slug='cofesti-meilleur-delegue',
        defaults={
            'event': cofesti_event,
            'title': "Élection du Meilleur Délégué — COFESTI 2026 (L1 à M2)",
            'activity_type': 'individual',
            'description': (
                "Candidature à l'élection officielle du Meilleur Délégué du Département d'Informatique. "
                "Cinq lauréats de niveau (L1, L2, L3, M1, M2) sont distingués le 17 décembre avant la finale du 18 décembre "
                "et la proclamation du titre général le 19 décembre au Gala. Vote en ligne du 9 au 16 décembre à 50 FCFA/vote."
            ),
            'rules': (
                "1. Inscriptions ouvertes du 30 novembre au 5 décembre 2026.\n"
                "2. Présentation des candidats : 6 au 8 décembre · Votes en ligne : 9 au 16 décembre (50 FCFA/vote).\n"
                "3. Lauréats de niveau (L1 à M2) : 17 décembre · Finale : 18 décembre · Proclamation au Gala : 19 décembre."
            ),
            'date_activity': timezone.make_aware(datetime.datetime(2026, 12, 5, 23, 59)),
            'location': "Département d'Informatique — UY1",
            'price': Decimal('0.00'),
            'image': 'activities/cofesti_parrainage.jpg',
            'is_active': True,
        }
    )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0058_sync_cofesti_official_programme'),
    ]

    operations = [
        migrations.RunPython(add_castings_and_delegate_activities, noop_reverse),
    ]

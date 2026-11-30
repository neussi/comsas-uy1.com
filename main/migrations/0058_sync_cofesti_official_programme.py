from django.db import migrations
import datetime
from decimal import Decimal
from django.utils import timezone


def sync_cofesti_official_data(apps, schema_editor):
    CofestiEdition = apps.get_model('main', 'CofestiEdition')
    CofestiSportTournament = apps.get_model('main', 'CofestiSportTournament')
    CofestiPicnic = apps.get_model('main', 'CofestiPicnic')
    Event = apps.get_model('main', 'Event')
    EventActivity = apps.get_model('main', 'EventActivity')

    # 1. Mise à jour de l'édition COFESTI 2026 officielle (30 nov. — 19 déc. 2026)
    edition, _ = CofestiEdition.objects.update_or_create(
        year=2026,
        defaults={
            'edition_number': 1,
            'title': "COFESTI 2026 — Le festival étudiant du Département d'Informatique",
            'theme': "Célébration, Excellence, Innovation & Solidarité Estudiantine",
            'slogan': "Retrouvez les tournois, les pique-niques, l'appel à projets, Miss & Master et la soirée de parrainage du Département Informatique.",
            'description': (
                "Programme officiel du COFESTI 2026 (COM.S.AS — Université de Yaoundé I) du 30 novembre au 19 décembre 2026 : "
                "Tournoi de Football & Sports universitaires, 15 consoles Gaming & Jeux de salle au RU n°2, "
                "Pique-niques thématiques & Cinéma plein air, Appel à projets technologiques, Élection Miss & Master "
                "et Grande Soirée de Parrainage & Gala."
            ),
            'start_date': datetime.date(2026, 11, 30),
            'end_date': datetime.date(2026, 12, 19),
            'location': "Université de Yaoundé I — RU n°2, Stade UY1, Cité U, Musée national & Monument de la Réunification",
            'is_active': True,
            'miss_master_active': True,
            'miss_master_voting_open': True,
            'sports_active': True,
            'sports_registrations_open': True,
            'games_active': True,
            'games_registrations_open': True,
            'picnics_active': True,
            'picnics_booking_open': True,
            'sponsorship_gala_active': True,
            'sponsorship_registrations_open': True,
            'vote_unit_price': Decimal('100.00'),
        }
    )

    # 2. Mise à jour des tournois sportifs & gaming selon le programme officiel
    tournaments_updates = [
        (
            'football_m',
            'Tournoi Officiel de Football (8 équipes · 2 poules de 4)',
            Decimal('30000.00'),
            "Compétition majeure de football universitaire réunissant 8 équipes en 2 poules de 4 (matchs aller simple). "
            "Frais uniques par équipe : 25 000 FCFA d'affiliation + 5 000 FCFA d'arbitrage inclus pour tout le tournoi (30 000 FCFA au total). "
            "Match d'ouverture le 30 nov. à 12h, demi-finales le 16 déc. et Grande Finale le 19 déc. à 14h au Stade UY1.",
            1,
        ),
        (
            'basketball_m',
            'Basketball Universitaire (Gratuit & ouvert à tous)',
            Decimal('0.00'),
            "Rencontres et animations sportives de Basketball sur les plateaux sportifs UY1 du 30 novembre au 18 décembre. "
            "Entièrement gratuit et ouvert à tous les étudiants du département.",
            2,
        ),
        (
            'handball',
            'Handball Universitaire (Gratuit & ouvert à tous)',
            Decimal('0.00'),
            "Rencontres amicales et tournois récréatifs de Handball du 30 novembre au 18 décembre sur les plateaux sportifs UY1. Gratuit.",
            3,
        ),
        (
            'volleyball',
            'Volley-ball Universitaire (Gratuit & ouvert à tous)',
            Decimal('0.00'),
            "Animations et matchs de Volley-ball ouverts sans frais à tous les étudiants du 30 novembre au 18 décembre.",
            4,
        ),
        (
            'tennis',
            'Tennis Universitaire (Gratuit & ouvert à tous)',
            Decimal('0.00'),
            "Initiations et rencontres récréatives de Tennis sur les plateaux sportifs UY1 du 30 novembre au 18 décembre. Gratuit.",
            5,
        ),
        (
            'gaming_fifa',
            'Gaming Consoles — FIFA & PES (100 joueurs · 16–18 déc.)',
            Decimal('3000.00'),
            "Trois journées de tournois et jeux libres au Restaurant U n°2 (16—18 déc. dès 08h00) : "
            "15 consoles disponibles (10 postes tournois dédiés et 5 postes jeu libre). "
            "Inscription 3 jours jeu libre : 2 000 FCFA · Formule compétition officielle : 3 000 FCFA.",
            6,
        ),
        (
            'gaming_storm',
            'Gaming Consoles — Naruto Storm, Blur & King of Fighters',
            Decimal('3000.00'),
            "Tournois à élimination directe sur Naruto Storm, Blur et King of Fighters (KOF) du 16 au 18 décembre au RU n°2. "
            "Inscription accès libre 3 jours : 2 000 FCFA · Formule compétition : 3 000 FCFA. Grandes Finales sur écran géant le 18 déc.",
            7,
        ),
        (
            'strategy_chess',
            'Jeux de Stratégie — Échecs & Dames (5 échiquiers · 5 damiers)',
            Decimal('2000.00'),
            "Compétitions de stratégie au Restaurant Universitaire n°2 du 16 au 18 décembre : "
            "5 échiquiers et 5 damiers supervisés par les arbitres COMSAS. Demi-finales et finales le 18 décembre.",
            8,
        ),
        (
            'strategy_ludo',
            'Jeux de Société — Ludo & Monopoly (5 plateaux)',
            Decimal('2000.00'),
            "Tables de Ludo (5 plateaux) et Monopoly au Restaurant Universitaire n°2 du 16 au 18 décembre dès 08h00.",
            9,
        ),
    ]

    for cat, title, fee, desc, order in tournaments_updates:
        obj = CofestiSportTournament.objects.filter(edition=edition, category=cat).first()
        if obj:
            obj.title = title
            obj.registration_fee = fee
            obj.rules_summary = desc
            obj.order = order
            obj.save()
        else:
            CofestiSportTournament.objects.create(
                edition=edition,
                category=cat,
                title=title,
                registration_fee=fee,
                rules_summary=desc,
                order=order,
            )

    # Rendre les anciens doublons féminins gratuits/cohérents s'ils existent
    CofestiSportTournament.objects.filter(
        edition=edition, category__in=['football_f', 'basketball_f']
    ).update(registration_fee=Decimal('0.00'))

    # 3. Mise à jour complète des 7 sorties / pique-niques officiels
    picnics_data = [
        (
            1,
            "Retour à l'enfance",
            "Cité Universitaire UY1",
            datetime.date(2026, 12, 1),
            Decimal('3500.00'),
            "Une parenthèse conviviale à la Cité U pour renouer avec les souvenirs, les jeux et les plaisirs simples d'enfance "
            "(14h00–19h00), prolongée dès 19h00 par une projection cinématographique en plein air facultative. Capacité stricte : 30 places.",
        ),
        (
            2,
            "Et si on apprenait à se connaître",
            "Musée national du Cameroun",
            datetime.date(2026, 12, 5),
            Decimal('5000.00'),
            "Une rencontre au Musée national pensée pour créer des liens durables entre promotions (L1 à M2) dans un cadre patrimonial et détendu "
            "(14h00–19h00), avec brise-glace, speed-meeting académique et cinéma plein air dès 19h00. Jauge : 30 à 80 places.",
        ),
        (
            3,
            "Africa Vibes",
            "Musée national du Cameroun",
            datetime.date(2026, 12, 10),
            Decimal('5000.00'),
            "Une célébration vibrante des cultures, des sonorités et des énergies africaines au Musée national (14h00–19h00) : "
            "quiz panafricain, saveurs locales, scène ouverte et projection cinéma d'auteur africain dès 19h00. Jauge : 30 à 80 places.",
        ),
        (
            4,
            "OTAKU Experience",
            "Monument de la Réunification",
            datetime.date(2026, 12, 15),
            Decimal('5000.00'),
            "L'après-midi de référence des passionnés de manga, anime et pop-culture japonaise (14h00–19h00) : "
            "blind-test OST géant, grand quiz anime par guildes, pause bento, défilé cosplay et projection anime sur grand écran dès 19h00. Jauge : 30 à 80 places.",
        ),
        (
            5,
            "Pique-niques simultanés du 17 décembre",
            "Campus UY1, Musée national & Monument de la Réunification",
            datetime.date(2026, 12, 17),
            Decimal('3500.00'),
            "Trois sites accueillent le même jour des pique-niques de 14h00 à 19h00 (cinéma facultatif dès 19h00). "
            "Tarif : 3 500 FCFA au campus UY1 · 5 000 FCFA au Musée national ou au Monument de la Réunification.",
        ),
        (
            6,
            "Gospel & Christmas Experience",
            "Monument de la Réunification",
            datetime.date(2026, 12, 18),
            Decimal('5000.00'),
            "Une célébration chaleureuse aux couleurs de Noël et de la fraternité (vendredi 18 décembre, 14h00–19h00) : "
            "chorale gospel live, chants de Noël participatifs, goûter de fête, échange de vœux et projection d'un film de Noël dès 19h00. Jauge : 30 à 80 places.",
        ),
        (
            7,
            "Pique-niques au campus et au Musée (18 déc.)",
            "Campus UY1 & Musée national du Cameroun",
            datetime.date(2026, 12, 18),
            Decimal('3500.00'),
            "Retrouvez les sorties du vendredi 18 décembre (14h00–19h00, cinéma facultatif dès 19h00) au campus UY1 (3 500 FCFA) "
            "et au Musée national (5 000 FCFA), en parallèle du pique-nique Gospel au Monument de la Réunification.",
        ),
    ]

    # Mettre à jour les 5 premiers existants par ordre ou créer les nouveaux
    existing_picnics = list(CofestiPicnic.objects.filter(edition=edition).order_by('order', 'id'))
    for idx, (order, theme, loc, pdate, price, desc) in enumerate(picnics_data):
        if idx < len(existing_picnics):
            p = existing_picnics[idx]
            p.theme = theme
            p.location = loc
            p.picnic_date = pdate
            p.cinema_date = pdate
            p.price = price
            p.description = desc
            p.order = order
            p.is_active = True
            p.save()
        else:
            CofestiPicnic.objects.create(
                edition=edition,
                theme=theme,
                location=loc,
                picnic_date=pdate,
                cinema_date=pdate,
                price=price,
                description=desc,
                order=order,
                is_active=True,
            )

    # 4. Créer l'événement parent COFESTI 2026 et l'activité "Appel à projets"
    cofesti_event = Event.objects.filter(title_fr__icontains='COFESTI 2026').first()
    if not cofesti_event:
        cofesti_event = Event.objects.create(
            title_fr="COFESTI 2026 — Festival Étudiant du Département d'Informatique",
            title_en="COFESTI 2026 — Computer Science Department Student Festival",
            description_fr=edition.description,
            description_en="Official annual festival of the Computer Science Department (UY1) from Nov 30 to Dec 19, 2026.",
            date_event=timezone.make_aware(datetime.datetime(2026, 11, 30, 12, 0)),
            registration_deadline=timezone.make_aware(datetime.datetime(2026, 12, 19, 18, 0)),
            location="Université de Yaoundé I — Restaurant U n°2 & Stade UY1",
            is_active=True,
            is_featured=True,
        )

    EventActivity.objects.update_or_create(
        slug='cofesti-appel-a-projets',
        defaults={
            'event': cofesti_event,
            'title': "Appel à Projets Technologiques — COFESTI 2026",
            'activity_type': 'individual',
            'description': (
                "Présentez votre projet technologique au comité du festival COFESTI 2026 ! "
                "Du 30 novembre au 19 décembre 2026, déposez votre idée ou prototype dans l'un des 9 domaines d'innovation : "
                "Développement web et mobile, Génie logiciel, Bases de données et systèmes d'information, Systèmes et réseaux, "
                "Cloud et DevOps, Cybersécurité, Intelligence artificielle et données, Internet des objets (IoT), Infographie et design UX."
            ),
            'rules': (
                "1. Indiquez clairement le domaine de votre projet et ce que vous souhaitez réaliser.\n"
                "2. Ouvert à tous les étudiants du Département d'Informatique (Licence 1 à Doctorat, en individuel ou en groupe).\n"
                "3. Dépôt entièrement gratuit en ligne du 30 novembre au 19 décembre 2026.\n"
                "4. Les projets sélectionnés seront mis en valeur devant la communauté et les partenaires du COM.S.AS."
            ),
            'date_activity': timezone.make_aware(datetime.datetime(2026, 12, 19, 18, 0)),
            'location': "En ligne & Restaurant Universitaire n°2 — UY1",
            'price': Decimal('0.00'),
            'image': 'activities/cofesti_appel_a_projets.jpg',
            'is_active': True,
        }
    )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0057_cofesticandidate_campaign_message_and_more'),
    ]

    operations = [
        migrations.RunPython(sync_cofesti_official_data, noop_reverse),
    ]

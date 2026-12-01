from decimal import Decimal
import uuid

from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from main.models import (
    CofestiCandidate,
    CofestiEdition,
    CofestiPayout,
    CofestiPicnic,
    CofestiPicnicBooking,
    CofestiSportTournament,
    CofestiTeam,
    CofestiVote,
    EventActivity,
    EventActivityApplication,
    Match,
    Mentee,
    Mentor,
    SponsorshipSession,
)
from main.propenta_service import LOCKED_TREASURY_ACCOUNTS, PropentaPayAPIClient
from .views import custom_staff_member_required


def _get_active_edition():
    edition = CofestiEdition.objects.filter(is_active=True).order_by('-year').first()
    if not edition:
        edition = CofestiEdition.objects.order_by('-year').first()
    return edition


def _compute_finance_breakdown(edition):
    mentors_qs = Mentor.objects.all()
    mentees_qs = Mentee.objects.all()
    candidates_qs = CofestiCandidate.objects.filter(edition=edition) if edition else CofestiCandidate.objects.all()
    votes_qs = CofestiVote.objects.filter(edition=edition, status='completed') if edition else CofestiVote.objects.filter(status='completed')
    teams_qs = CofestiTeam.objects.filter(tournament__edition=edition) if edition else CofestiTeam.objects.all()
    bookings_qs = CofestiPicnicBooking.objects.filter(picnic__edition=edition) if edition else CofestiPicnicBooking.objects.all()
    cofesti_apps_qs = EventActivityApplication.objects.filter(activity__slug__startswith='cofesti-')

    mentee_paid = mentees_qs.filter(is_paid=True).aggregate(t=Sum('amount'))['t'] or Decimal('0')
    mentee_pending = mentees_qs.filter(is_paid=False).aggregate(t=Sum('amount'))['t'] or Decimal('0')

    cand_paid = candidates_qs.filter(is_paid=True).aggregate(t=Sum('application_fee'))['t'] or Decimal('0')
    cand_pending = candidates_qs.filter(is_paid=False).aggregate(t=Sum('application_fee'))['t'] or Decimal('0')

    votes_paid = votes_qs.aggregate(t=Sum('amount'))['t'] or Decimal('0')
    votes_count = votes_qs.aggregate(t=Sum('vote_count'))['t'] or 0

    teams_paid = sum((t.tournament.registration_fee for t in teams_qs.filter(is_confirmed=True).select_related('tournament')), Decimal('0'))
    teams_pending = sum((t.tournament.registration_fee for t in teams_qs.filter(is_confirmed=False).select_related('tournament')), Decimal('0'))

    picnic_paid = sum((b.picnic.price for b in bookings_qs.filter(is_paid=True).select_related('picnic')), Decimal('0'))
    picnic_pending = sum((b.picnic.price for b in bookings_qs.filter(is_paid=False).select_related('picnic')), Decimal('0'))

    total_collected = mentee_paid + cand_paid + votes_paid + teams_paid + picnic_paid
    total_pending = mentee_pending + cand_pending + teams_pending + picnic_pending
    total_withdrawn = CofestiPayout.objects.filter(status__in=['SUCCESS', 'PENDING']).aggregate(t=Sum('amount'))['t'] or Decimal('0')

    activities_stats = [
        {
            'name': 'Parrainage (Filleuls 10 000 F, Parrains Gratuits)',
            'icon': 'fa-user-friends',
            'registered': mentors_qs.count() + mentees_qs.count(),
            'paid_count': mentees_qs.filter(is_paid=True).count(),
            'pending_count': mentees_qs.filter(is_paid=False).count(),
            'collected': mentee_paid,
            'pending': mentee_pending,
            'manage_url_name': 'admin_cofesti_sponsorship',
        },
        {
            'name': 'Miss & Master (Candidatures 2 000 F)',
            'icon': 'fa-crown',
            'registered': candidates_qs.count(),
            'paid_count': candidates_qs.filter(is_paid=True).count(),
            'pending_count': candidates_qs.filter(is_paid=False).count(),
            'collected': cand_paid,
            'pending': cand_pending,
            'manage_url_name': 'admin_cofesti_miss_master',
        },
        {
            'name': 'Miss & Master (Votes en ligne 100 F/voix)',
            'icon': 'fa-vote-yea',
            'registered': votes_count,
            'paid_count': votes_qs.count(),
            'pending_count': 0,
            'collected': votes_paid,
            'pending': Decimal('0'),
            'manage_url_name': 'admin_cofesti_miss_master',
        },
        {
            'name': 'Sports & Gaming (Tournois)',
            'icon': 'fa-futbol',
            'registered': teams_qs.count(),
            'paid_count': teams_qs.filter(is_confirmed=True).count(),
            'pending_count': teams_qs.filter(is_confirmed=False).count(),
            'collected': teams_paid,
            'pending': teams_pending,
            'manage_url_name': 'admin_cofesti_sports',
        },
        {
            'name': 'Pique-niques & Excursions',
            'icon': 'fa-umbrella-beach',
            'registered': bookings_qs.count(),
            'paid_count': bookings_qs.filter(is_paid=True).count(),
            'pending_count': bookings_qs.filter(is_paid=False).count(),
            'collected': picnic_paid,
            'pending': picnic_pending,
            'manage_url_name': 'admin_cofesti_picnics',
        },
        {
            'name': 'Appel à Projets, Castings & Délégué (Gratuit)',
            'icon': 'fa-rocket',
            'registered': cofesti_apps_qs.count(),
            'paid_count': cofesti_apps_qs.count(),
            'pending_count': 0,
            'collected': Decimal('0'),
            'pending': Decimal('0'),
            'manage_url_name': 'admin_cofesti_applications',
        },
    ]

    return {
        'activities_stats': activities_stats,
        'total_collected': total_collected,
        'total_pending': total_pending,
        'total_withdrawn': total_withdrawn,
        'mentors_count': mentors_qs.count(),
        'mentees_count': mentees_qs.count(),
        'matches_count': Match.objects.count(),
        'candidates_count': candidates_qs.count(),
        'votes_count': votes_count,
        'teams_count': teams_qs.count(),
        'bookings_count': bookings_qs.count(),
        'apps_count': cofesti_apps_qs.count(),
    }


@custom_staff_member_required
def cofesti_dashboard(request):
    edition = _get_active_edition()

    if request.method == 'POST' and edition:
        action = request.POST.get('action')
        if action == 'update_edition':
            edition.title = request.POST.get('title', edition.title).strip() or edition.title
            edition.theme = request.POST.get('theme', edition.theme).strip()
            edition.slogan = request.POST.get('slogan', edition.slogan).strip()
            edition.location = request.POST.get('location', edition.location).strip()
            edition.description = request.POST.get('description', edition.description).strip()
            try:
                edition.vote_unit_price = Decimal(request.POST.get('vote_unit_price', edition.vote_unit_price))
                edition.mentee_gala_fee = Decimal(request.POST.get('mentee_gala_fee', edition.mentee_gala_fee))
            except Exception:
                pass
            edition.save()
            messages.success(request, "Informations générales de l'édition COFESTI mises à jour.")
            return redirect('admin_cofesti_dashboard')

        toggle_map = {
            'toggle_miss_master_voting': ('miss_master_voting_open', 'Votes Miss & Master'),
            'toggle_miss_master_active': ('miss_master_active', 'Pôle Miss & Master'),
            'toggle_sports': ('sports_registrations_open', 'Inscriptions Sports'),
            'toggle_games': ('games_registrations_open', 'Inscriptions Gaming'),
            'toggle_picnics': ('picnics_booking_open', 'Réservations Pique-niques'),
            'toggle_sponsorship': ('sponsorship_registrations_open', 'Inscriptions Parrainage'),
        }
        if action in toggle_map:
            field, label = toggle_map[action]
            new_val = not getattr(edition, field)
            setattr(edition, field, new_val)
            edition.save(update_fields=[field])
            state_txt = "ouvertes" if new_val else "fermées"
            messages.success(request, f"{label} désormais {state_txt}.")
        return redirect('admin_cofesti_dashboard')

    stats = _compute_finance_breakdown(edition)
    balance_info = None
    try:
        balance_info = PropentaPayAPIClient().get_balance()
    except Exception:
        balance_info = None

    context = {
        'edition': edition,
        'balance_info': balance_info,
        'treasury_accounts': LOCKED_TREASURY_ACCOUNTS,
        **stats,
    }
    return render(request, 'admin_dashboard/cofesti/dashboard.html', context)


@custom_staff_member_required
def cofesti_finances(request):
    edition = _get_active_edition()
    client = PropentaPayAPIClient()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'treasury_payout':
            method = request.POST.get('method', '').strip().upper()
            raw_amount = request.POST.get('amount', '0').strip()
            note = request.POST.get('note', '').strip()
            try:
                amount_val = int(Decimal(raw_amount))
            except Exception:
                amount_val = 0

            if method not in LOCKED_TREASURY_ACCOUNTS:
                messages.error(request, "Opérateur invalide. Choisissez Orange Money ou MTN Mobile Money.")
            elif amount_val < 100:
                messages.error(request, "Le montant minimum de retrait est de 100 FCFA.")
            else:
                account = LOCKED_TREASURY_ACCOUNTS[method]
                tx_ref = f"COFESTI-OUT-{uuid.uuid4().hex[:10].upper()}"
                res = client.treasury_payout(method=method, amount=amount_val)
                payout = CofestiPayout.objects.create(
                    method=method,
                    recipient_name=account['name'],
                    recipient_phone=account['phone'],
                    amount=Decimal(str(amount_val)),
                    transaction_ref=res.get('transaction_ref') or tx_ref,
                    external_tx_id=str(res.get('external_tx_id') or res.get('reference') or ''),
                    status='SUCCESS' if res.get('success') else 'FAILED',
                    error_reason='' if res.get('success') else str(res.get('error') or res.get('message') or 'Erreur API'),
                    initiated_by=request.user,
                    notes=note,
                )
                if res.get('success'):
                    messages.success(
                        request,
                        f"Retrait de {amount_val} FCFA envoyé vers {account['name']} ({account['display_phone']} - {account['label']}). Réf : {payout.transaction_ref}"
                    )
                else:
                    messages.error(
                        request,
                        f"Échec du retrait Propenta Pay : {res.get('error') or res.get('message') or 'Erreur API'}"
                    )
        return redirect('admin_cofesti_finances')

    stats = _compute_finance_breakdown(edition)
    balance_info = None
    try:
        balance_info = client.get_balance()
    except Exception:
        balance_info = None

    payouts = CofestiPayout.objects.select_related('initiated_by').order_by('-created_at')[:30]

    context = {
        'edition': edition,
        'balance_info': balance_info,
        'treasury_accounts': LOCKED_TREASURY_ACCOUNTS,
        'payouts': payouts,
        **stats,
    }
    return render(request, 'admin_dashboard/cofesti/finances.html', context)


@custom_staff_member_required
def cofesti_miss_master(request):
    edition = _get_active_edition()

    if request.method == 'POST':
        action = request.POST.get('action')
        cand_id = request.POST.get('candidate_id')

        if action == 'toggle_voting' and edition:
            edition.miss_master_voting_open = not edition.miss_master_voting_open
            edition.save(update_fields=['miss_master_voting_open'])
            messages.success(
                request,
                "Votes Miss & Master ouverts !" if edition.miss_master_voting_open else "Votes Miss & Master suspendus."
            )
        elif action == 'toggle_active' and edition:
            edition.miss_master_active = not edition.miss_master_active
            edition.save(update_fields=['miss_master_active'])
            messages.success(
                request,
                "Pôle Miss & Master activé !" if edition.miss_master_active else "Pôle Miss & Master mis en pause."
            )
        elif action == 'update_settings' and edition:
            try:
                edition.vote_unit_price = Decimal(request.POST.get('vote_unit_price', edition.vote_unit_price))
                edition.save(update_fields=['vote_unit_price'])
                messages.success(request, "Tarif du vote Miss & Master mis à jour.")
            except Exception:
                messages.error(request, "Montant invalide.")
        elif cand_id:
            cand = get_object_or_404(CofestiCandidate, pk=cand_id)
            if action == 'toggle_approve':
                cand.is_approved = not cand.is_approved
                cand.status = 'approved' if cand.is_approved else 'pending'
                cand.save(update_fields=['is_approved', 'status'])
                messages.success(request, f"{cand.name} : {'validé(e)' if cand.is_approved else 'mis(e) en attente'}.")
            elif action == 'mark_paid':
                cand.is_paid = True
                cand.pay_later = False
                cand.save(update_fields=['is_paid', 'pay_later'])
                messages.success(request, f"Frais de candidature (2 000 FCFA) confirmés pour {cand.name}.")
            elif action == 'delete_candidate':
                name = cand.name
                cand.delete()
                messages.success(request, f"Candidat(e) {name} supprimé(e).")
        return redirect('admin_cofesti_miss_master')

    qs = CofestiCandidate.objects.filter(edition=edition) if edition else CofestiCandidate.objects.all()
    miss_list = qs.filter(contest_type='miss').prefetch_related('photos').order_by('-votes_count', '-created_at')
    master_list = qs.filter(contest_type='master').prefetch_related('photos').order_by('-votes_count', '-created_at')
    recent_votes = CofestiVote.objects.select_related('candidate').filter(status='completed').order_by('-created_at')[:25]

    context = {
        'edition': edition,
        'miss_list': miss_list,
        'master_list': master_list,
        'recent_votes': recent_votes,
    }
    return render(request, 'admin_dashboard/cofesti/miss_master.html', context)


@custom_staff_member_required
def cofesti_sports(request):
    edition = _get_active_edition()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'toggle_tournament':
            t = get_object_or_404(CofestiSportTournament, pk=request.POST.get('tournament_id'))
            t.is_open = not t.is_open
            t.save(update_fields=['is_open'])
            messages.success(request, f"Tournoi « {t.title} » : {'ouvert' if t.is_open else 'fermé'}.")
        elif action == 'save_tournament' and edition:
            tid = request.POST.get('tournament_id')
            t = get_object_or_404(CofestiSportTournament, pk=tid) if tid else CofestiSportTournament(edition=edition)
            t.title = request.POST.get('title', t.title).strip()
            t.category = request.POST.get('category', t.category or 'football').strip()
            t.location = request.POST.get('location', t.location).strip()
            t.rules_summary = request.POST.get('rules_summary', t.rules_summary).strip()
            try:
                t.registration_fee = Decimal(request.POST.get('registration_fee', t.registration_fee or 0))
            except Exception:
                pass
            t.is_open = request.POST.get('is_open') == 'on'
            t.save()
            messages.success(request, f"Tournoi « {t.title} » enregistré.")
        elif action == 'mark_team_paid':
            team = get_object_or_404(CofestiTeam, pk=request.POST.get('team_id'))
            team.is_confirmed = True
            team.pay_later = False
            team.save(update_fields=['is_confirmed', 'pay_later'])
            messages.success(request, f"Paiement confirmé pour l'équipe {team.name}.")
        elif action == 'delete_team':
            team = get_object_or_404(CofestiTeam, pk=request.POST.get('team_id'))
            name = team.name
            team.delete()
            messages.success(request, f"Équipe {name} supprimée.")
        return redirect('admin_cofesti_sports')

    tournaments = CofestiSportTournament.objects.filter(edition=edition).order_by('order', 'id') if edition else CofestiSportTournament.objects.all()
    teams = CofestiTeam.objects.select_related('tournament').order_by('-created_at')

    context = {
        'edition': edition,
        'tournaments': tournaments,
        'teams': teams,
        'category_choices': CofestiSportTournament._meta.get_field('category').choices,
    }
    return render(request, 'admin_dashboard/cofesti/sports.html', context)


@custom_staff_member_required
def cofesti_picnics(request):
    edition = _get_active_edition()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'toggle_picnic':
            p = get_object_or_404(CofestiPicnic, pk=request.POST.get('picnic_id'))
            p.is_active = not p.is_active
            p.save(update_fields=['is_active'])
            messages.success(request, f"Sortie « {p.theme} » : {'ouverte' if p.is_active else 'fermée'}.")
        elif action == 'save_picnic' and edition:
            pid = request.POST.get('picnic_id')
            p = get_object_or_404(CofestiPicnic, pk=pid) if pid else CofestiPicnic(edition=edition)
            p.theme = request.POST.get('theme', p.theme).strip()
            p.location = request.POST.get('location', p.location).strip()
            p.description = request.POST.get('description', p.description).strip()
            pdate = request.POST.get('picnic_date', '').strip()
            if pdate:
                p.picnic_date = pdate
            try:
                p.price = Decimal(request.POST.get('price', p.price or 0))
            except Exception:
                pass
            p.is_active = request.POST.get('is_active') == 'on'
            p.save()
            messages.success(request, f"Sortie « {p.theme} » enregistrée.")
        elif action == 'mark_booking_paid':
            b = get_object_or_404(CofestiPicnicBooking, pk=request.POST.get('booking_id'))
            b.is_paid = True
            b.pay_later = False
            b.save(update_fields=['is_paid', 'pay_later'])
            messages.success(request, f"Paiement confirmé pour {b.full_name}.")
        elif action == 'delete_booking':
            b = get_object_or_404(CofestiPicnicBooking, pk=request.POST.get('booking_id'))
            name = b.full_name
            b.delete()
            messages.success(request, f"Réservation de {name} supprimée.")
        return redirect('admin_cofesti_picnics')

    picnics = CofestiPicnic.objects.filter(edition=edition).order_by('order', 'picnic_date') if edition else CofestiPicnic.objects.all()
    bookings = CofestiPicnicBooking.objects.select_related('picnic').order_by('-created_at')

    context = {
        'edition': edition,
        'picnics': picnics,
        'bookings': bookings,
    }
    return render(request, 'admin_dashboard/cofesti/picnics.html', context)


@custom_staff_member_required
def cofesti_sponsorship(request):
    edition = _get_active_edition()
    session = SponsorshipSession.objects.filter(is_active=True).first() or SponsorshipSession.objects.order_by('-start_date').first()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_sponsorship_settings':
            if edition:
                edition.sponsorship_registrations_open = request.POST.get('sponsorship_registrations_open') == 'on'
                try:
                    edition.mentee_gala_fee = Decimal(request.POST.get('mentee_gala_fee', edition.mentee_gala_fee))
                except Exception:
                    pass
                edition.save(update_fields=['sponsorship_registrations_open', 'mentee_gala_fee'])
            if session:
                session.name = request.POST.get('session_name', session.name).strip() or session.name
                session.description = request.POST.get('session_description', session.description).strip()
                session.save(update_fields=['name', 'description'])
            messages.success(request, "Paramètres du Parrainage & Gala mis à jour.")
        elif action == 'add_mentor' and session:
            m = Mentor.objects.create(
                session=session,
                first_name=request.POST.get('first_name', '').strip(),
                last_name=request.POST.get('last_name', '').strip(),
                email=request.POST.get('email', '').strip(),
                phone=request.POST.get('phone', '').strip(),
                level=request.POST.get('level', 'M2').strip(),
                filiere_option=request.POST.get('filiere_option', 'Informatique UY1').strip(),
                profession=request.POST.get('profession', 'Étudiant / Professionnel').strip(),
                amount=Decimal('0.00'),
                is_paid=True,
                payment_status='confirmed',
                paid_at=timezone.now(),
                transaction_id=f"ADMIN-PARRAIN-{uuid.uuid4().hex[:8].upper()}",
            )
            try:
                from main.utils import generate_sponsorship_pass
                generate_sponsorship_pass(m)
            except Exception:
                pass
            messages.success(request, f"Parrain {m.first_name} {m.last_name} ajouté avec Pass généré.")
        elif action == 'add_mentee' and session:
            is_paid = request.POST.get('is_paid') == 'on'
            fee = edition.mentee_gala_fee if edition else Decimal('10000.00')
            m = Mentee.objects.create(
                session=session,
                first_name=request.POST.get('first_name', '').strip(),
                last_name=request.POST.get('last_name', '').strip(),
                email=request.POST.get('email', '').strip(),
                phone=request.POST.get('phone', '').strip(),
                level=request.POST.get('level', 'L1').strip(),
                filiere_option=request.POST.get('filiere_option', 'Informatique UY1').strip(),
                desired_specialty=request.POST.get('desired_specialty', 'Développement / IA').strip(),
                amount=fee,
                is_paid=is_paid,
                pay_later=not is_paid,
                payment_status='confirmed' if is_paid else 'pending',
                paid_at=timezone.now() if is_paid else None,
                transaction_id=f"ADMIN-FILLEUL-{uuid.uuid4().hex[:8].upper()}",
            )
            try:
                from main.utils import generate_sponsorship_pass
                generate_sponsorship_pass(m)
            except Exception:
                pass
            messages.success(request, f"Filleul {m.first_name} {m.last_name} ajouté avec Pass généré.")
        elif action == 'mark_mentee_paid':
            m = get_object_or_404(Mentee, pk=request.POST.get('mentee_id'))
            m.is_paid = True
            m.pay_later = False
            m.payment_status = 'confirmed'
            m.paid_at = timezone.now()
            m.save(update_fields=['is_paid', 'pay_later', 'payment_status', 'paid_at'])
            messages.success(request, f"Paiement (10 000 FCFA) confirmé pour le filleul {m.first_name} {m.last_name}.")
        elif action == 'delete_mentee':
            m = get_object_or_404(Mentee, pk=request.POST.get('mentee_id'))
            name = f"{m.first_name} {m.last_name}"
            m.delete()
            messages.success(request, f"Filleul {name} supprimé.")
        elif action == 'delete_mentor':
            m = get_object_or_404(Mentor, pk=request.POST.get('mentor_id'))
            name = f"{m.first_name} {m.last_name}"
            m.delete()
            messages.success(request, f"Parrain {name} supprimé.")
        return redirect('admin_cofesti_sponsorship')

    mentors = Mentor.objects.order_by('-created_at')
    mentees = Mentee.objects.order_by('-created_at')
    matches_count = Match.objects.count()

    context = {
        'edition': edition,
        'session': session,
        'mentors': mentors,
        'mentees': mentees,
        'matches_count': matches_count,
        'mentees_paid_count': mentees.filter(is_paid=True).count(),
        'mentees_pending_count': mentees.filter(is_paid=False).count(),
    }
    return render(request, 'admin_dashboard/cofesti/sponsorship.html', context)


@custom_staff_member_required
def cofesti_applications(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_activity':
            act = get_object_or_404(EventActivity, pk=request.POST.get('activity_id'))
            act.title = request.POST.get('title', act.title).strip() or act.title
            act.description = request.POST.get('description', act.description).strip()
            act.location = request.POST.get('location', act.location).strip()
            try:
                act.price = Decimal(request.POST.get('price', act.price or 0))
            except Exception:
                pass
            act.is_open = request.POST.get('is_open') == 'on'
            act.save()
            messages.success(request, f"Activité « {act.title} » mise à jour.")
        else:
            app = get_object_or_404(EventActivityApplication, pk=request.POST.get('app_id'))
            if action == 'confirm_app':
                app.status = 'confirmed'
                app.save(update_fields=['status'])
                messages.success(request, f"Dossier de {app.full_name} confirmé.")
            elif action == 'delete_app':
                name = app.full_name
                app.delete()
                messages.success(request, f"Dossier de {name} supprimé.")
        return redirect('admin_cofesti_applications')

    slug_filter = request.GET.get('activity', '').strip()
    activities = EventActivity.objects.filter(slug__startswith='cofesti-').order_by('title')
    apps = EventActivityApplication.objects.select_related('activity').filter(activity__slug__startswith='cofesti-').order_by('-created_at')
    if slug_filter:
        apps = apps.filter(activity__slug=slug_filter)

    context = {
        'activities': activities,
        'apps': apps,
        'slug_filter': slug_filter,
    }
    return render(request, 'admin_dashboard/cofesti/applications.html', context)

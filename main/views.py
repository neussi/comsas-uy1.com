from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
import json
import uuid
import logging
import threading
from decimal import Decimal
from django.db import transaction
from django.contrib import messages

logger = logging.getLogger(__name__)
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse, FileResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.utils.translation import gettext as _
from django.core.mail import send_mail, EmailMessage
from django.template.loader import render_to_string
from django.conf import settings
from django.urls import reverse
from .models import (
    Member, Project, Event, EventRegistration, 
    News, Gallery, GalleryAlbum, Contact, SiteSettings,
    SponsorshipSession, Mentor, Mentee, Match,
    Contest, Candidate, Vote, Archive, ArchiveComment,
    JUINEdition, JUINCommission, JUINCommissionApplication, JUINCompetition,
    JUINActivity, JUINDonation, JUINSponsor, JUINTeam,
    ClubCommission, ClubCommissionApplication, ProjectSubmission, Donation,
    RequestDocument, Delegate, BlogArticle, PastPresident
)
from .forms import (
    MemberRegistrationForm, EventRegistrationForm, 
    ContactForm, JUINCommissionApplicationForm, 
    JUINDonationForm, JUINSponsorRequestForm
)
from .propenta_service import PropentaPaymentProcessor, PropentaWebhookHandler

from .utils import generate_ticket
from django.db.models import Q

def home(request):
    """Page d'accueil"""
    # Récupérer les paramètres du site
    site_settings = SiteSettings.objects.first()
    
    # Événements en vedette (prochains ou récents)
    featured_events = Event.objects.filter(
        is_featured=True,
        is_active=True,
        date_event__gte=timezone.now()
    ).order_by('date_event')[:3]
    if not featured_events.exists():
        featured_events = Event.objects.filter(is_active=True).order_by('-date_event')[:3]
    
    # Projets en vedette
    featured_projects = Project.objects.filter(is_featured=True)[:3]
    
    # Actualités récentes
    recent_news = News.objects.filter(is_published=True)[:4]
    
    # Galerie en vedette
    featured_gallery = Gallery.objects.filter(is_featured=True)[:6]
    if not featured_gallery.exists():
        featured_gallery = Gallery.objects.all().order_by('-created_at')[:6]
    
    # Membres du bureau
    bureau_members = Member.objects.filter(
        is_active=True
    )
    
    # Délégués de filières et niveaux
    featured_delegates = Delegate.objects.all().order_by('level', 'name')[:6]
    total_delegates = Delegate.objects.count()
    
    # Blog et articles
    featured_blog = BlogArticle.objects.filter(is_published=True).order_by('-published_at')[:3]
    
    # Archives académiques
    featured_archives = Archive.objects.all().order_by('-created_at')[:4]
    total_archives = Archive.objects.count()
    
    # Présidents
    past_presidents = PastPresident.objects.all().order_by('-mandate_end')[:3]
    
    # Statistiques pour la home
    total_members = Member.objects.filter(is_active=True).count()
    completed_projects = Project.objects.filter(status='completed').count()
    
    # Concours actifs pour la home
    active_contests = Contest.objects.filter(is_active=True).order_by('-start_date')[:3]
    
    # Edition JUIN actuelle
    juin_edition = JUINEdition.objects.filter(is_active=True).first()

    # Edition COFESTI actuelle
    cofesti_edition = CofestiEdition.get_current()
    
    # Modèles de requêtes pour la page d'accueil
    featured_request_docs = RequestDocument.objects.all().order_by('-downloads_count', '-created_at')[:5]
    total_request_docs = RequestDocument.objects.count()

    context = {
        'site_settings': site_settings,
        'featured_events': featured_events,
        'featured_projects': featured_projects,
        'recent_news': recent_news,
        'featured_gallery': featured_gallery,
        'bureau_members': bureau_members,
        'featured_delegates': featured_delegates,
        'total_delegates': total_delegates,
        'featured_blog': featured_blog,
        'featured_archives': featured_archives,
        'total_archives': total_archives,
        'past_presidents': past_presidents,
        'total_members': total_members,
        'completed_projects': completed_projects,
        'juin_edition': juin_edition,
        'cofesti_edition': cofesti_edition,
        'active_contests': active_contests,
        'featured_request_docs': featured_request_docs,
        'total_request_docs': total_request_docs,
    }

    return render(request, 'main/home.html', context)

def about(request):
    """Page à propos"""
    site_settings = SiteSettings.objects.first()
    
    # Statistiques
    total_members = Member.objects.filter(is_active=True).count()
    completed_projects = Project.objects.filter(status='completed').count()
    ongoing_projects = Project.objects.filter(status='ongoing').count()
    
    context = {
        'site_settings': site_settings,
        'total_members': total_members,
        'completed_projects': completed_projects,
        'ongoing_projects': ongoing_projects,
    }
    
    return render(request, 'main/about.html', context)

def mandate(request):
    """Page du Plan d'Action 2025-2026"""
    site_settings = SiteSettings.objects.first()
    
    # Récupérer les membres du bureau
    bureau_members = Member.objects.filter(
        member_type='bureau',
        is_active=True
    ).order_by('poste_bureau')
    
    context = {
        'site_settings': site_settings,
        'page_title': "Plan d'Action 2025-2026",
        'bureau_members': bureau_members,
    }
    return render(request, 'main/mandate.html', context)

@login_required
def member_profile(request):
    """Page de profil du membre connecté"""
    try:
        member = request.user.member
    except Member.DoesNotExist:
        messages.warning(request, "Vous n'avez pas encore de profil membre. Veuillez compléter votre inscription.")
        return redirect('register')
        
    return render(request, 'main/profile.html', {'member': member})

def public_member_profile(request, pk):
    """Profil public d'un membre (scanned via QR Code)"""
    member = get_object_or_404(Member, pk=pk)
    
    if not member.is_active:
        # Optionnel: afficher une page "Membre inactif" ou rediriger
        messages.error(request, "Ce profil n'est pas actif.")
        return redirect('home')
        
    return render(request, 'main/member_profile.html', {'member': member})


def members(request):
    """Page des membres"""
    # Membres du bureau
    from django.db.models import Case, When, Value, IntegerField
    
    bureau_order = Case(
        When(poste_bureau__iexact='Président', then=Value(1)),
        When(poste_bureau__iexact='Vice-Président 1', then=Value(2)),
        When(poste_bureau__iexact='Vice-Président 2', then=Value(3)),
        When(poste_bureau__iexact='Secrétaire Général', then=Value(4)),
        When(poste_bureau__iexact='Secrétaire', then=Value(5)),
        When(poste_bureau__iexact='Secrétaire Adjoint', then=Value(6)),
        When(poste_bureau__iexact='Trésorier', then=Value(7)),
        When(poste_bureau__iexact='Censeur', then=Value(8)),
        When(poste_bureau__iexact='Censeur Adjoint', then=Value(9)),
        When(poste_bureau__iexact='Commissaire aux Comptes 1', then=Value(10)),
        When(poste_bureau__iexact='Commissaire aux Comptes 2', then=Value(11)),
        When(poste_bureau__iexact='Conseiller Technique', then=Value(12)),
        default=Value(20),
        output_field=IntegerField(),
    )
    
    bureau_members = Member.objects.filter(
        member_type='bureau',
        is_active=True
    ).order_by(bureau_order, 'nom_prenom')    
    # Membres fondateurs
    founder_members = Member.objects.filter(
        member_type='founder',
        is_active=True
    )
    
    # Conseillers
    conseil_members = Member.objects.filter(
        member_type='conseil',
        is_active=True
    )
    general_members = Member.objects.filter(
        is_active=True
    )
    # Membres influents (avec bio)
    influential_members = Member.objects.filter(
        is_active=True,
        bio__isnull=False
    ).exclude(bio='')[:8]
    
    context = {
        'bureau_members': bureau_members,
        'founder_members': founder_members,
        'conseil_members': conseil_members,
        'influential_members': influential_members,
        'general_members': general_members,

    }
    
    return render(request, 'main/members.html', context)



def member_registration(request):
    """Inscription d'un nouveau membre"""
    if request.method == 'POST':
        form = MemberRegistrationForm(request.POST, request.FILES)  # Ajouter request.FILES
        if form.is_valid():
            member = form.save(commit=False)
            member.is_active = False  # En attente de validation par l'administration
            member.save()
            
            messages.success(
                request, 
                _('Votre demande d\'adhésion a été envoyée avec succès! '
                  'Vous recevrez une confirmation par email une fois votre compte validé.')
            )
            
            # Envoyer un email de notification à l'administration
            try:
                # Email pour l'administration
                admin_subject = 'Nouvelle demande d\'adhésion - COMS.A.S'
                # Email HTML pour admin
                from django.core.mail import EmailMultiAlternatives
                
                html_content = render_to_string('emails/membership_request_notification.html', {
                    'nom_prenom': member.nom_prenom,
                    'matricule': member.matricule,
                    'email': member.email,
                    'telephone': member.telephone,
                    'lieu_naissance': member.lieu_naissance,
                    'date_naissance': member.date_naissance,
                    'photo_status': 'Oui' if member.photo else 'Non',
                    'admin_url': request.build_absolute_uri('/admin-dashboard/members/'),
                })
                
                admin_message = f"""Nouvelle demande d'adhésion reçue:
                
Nom et Prénom: {member.nom_prenom}
Matricule: {member.matricule}
Email: {member.email}
Téléphone: {member.telephone}
Lieu de naissance: {member.lieu_naissance}
Date de naissance: {member.date_naissance}
Photo: {'Oui' if member.photo else 'Non'}
                
Veuillez vous connecter à l'administration pour valider ou rejeter cette demande."""
                
                email = EmailMultiAlternatives(
                    admin_subject,
                    admin_message,
                    settings.EMAIL_HOST_USER,
                    [settings.ASSOCIATION_EMAIL],
                )
                email.attach_alternative(html_content, "text/html")
                email.send(fail_silently=True)
                
                # Email de confirmation pour le membre
                member_subject = 'Demande d\'adhésion reçue - COMS.A.S'
                
                # Render HTML
                from django.template.loader import render_to_string
                from django.utils.html import strip_tags
                from django.core.mail import EmailMultiAlternatives
                
                context = {
                    'member': member,
                    'site_url': settings.SITE_URL,
                }
                
                html_content = render_to_string('emails/registration_confirmation.html', context)
                text_content = strip_tags(html_content)

                email = EmailMultiAlternatives(
                    member_subject,
                    text_content,
                    settings.DEFAULT_FROM_EMAIL,
                    [member.email],
                )
                email.attach_alternative(html_content, "text/html")
                email.send(fail_silently=True)
                

            except Exception as e:
                # Logger l'erreur mais ne pas bloquer l'inscription
                print(f"Erreur lors de l'envoi de l'email: {e}")
                pass
            
            return redirect('member_registration_success')
    else:
        form = MemberRegistrationForm()
    
    context = {
        'form': form,
        'page_title': _('Devenir membre'),
    }
    return render(request, 'main/member_registration.html', context)


def member_registration_success(request):
    """Page de confirmation après inscription"""
    context = {
        'page_title': _('Demande envoyée'),
    }
    return render(request, 'main/member_registration_success.html', context)

    

def projects(request):
    """Page des projets"""
    # Projets en cours
    ongoing_projects = Project.objects.filter(status='ongoing')
    
    # Projets terminés
    completed_projects = Project.objects.filter(status='completed')
    
    # Projets en planification
    planning_projects = Project.objects.filter(status='planning')
    
    context = {
        'ongoing_projects': ongoing_projects,
        'completed_projects': completed_projects,
        'planning_projects': planning_projects,
    }
    
    return render(request, 'main/projects.html', context)

def project_detail(request, pk):
    """Détail d'un projet"""
    project = get_object_or_404(Project, pk=pk)
    context = {'project': project}
    return render(request, 'main/project_detail.html', context)

def events(request):
    """Page des événements et activités du COMSAS"""
    now = timezone.now()
    all_events = Event.objects.all().order_by('-date_event')
    
    # Événements à venir
    upcoming_events = Event.objects.filter(
        date_event__gte=now,
        is_active=True
    ).order_by('date_event')
    
    # Tous les événements passés
    past_events = Event.objects.filter(
        date_event__lt=now
    ).order_by('-date_event')
    
    context = {
        'all_events': all_events,
        'upcoming_events': upcoming_events,
        'past_events': past_events,
        'now': now,
    }
    
    return render(request, 'main/events.html', context)

def event_detail(request, pk):
    """Détail d'un événement avec respect strict des dates d'inscription"""
    event = get_object_or_404(Event, pk=pk)
    now = timezone.now()
    
    # Vérifier si l'inscription est ouverte (date limite respectée et événement actif)
    can_register = event.is_registration_open
    
    if request.method == 'POST':
        if not can_register:
            messages.error(request, "Les inscriptions pour cet événement sont closes car la date limite d'inscription est dépassée.")
            return redirect('event_detail', pk=pk)

        form = EventRegistrationForm(request.POST, request.FILES, event=event)
        if form.is_valid():
            # Si le code a déjà été consommé par ce même participant (double-clic ou actualisation)
            if getattr(form, 'is_duplicate_submission', False):
                existing_reg = None
                if getattr(form, 'cleaned_code_obj', None) and form.cleaned_code_obj.used_by:
                    existing_reg = form.cleaned_code_obj.used_by
                else:
                    input_email = (request.POST.get('email') or '').strip()
                    existing_reg = EventRegistration.objects.filter(
                        event=event,
                        email__iexact=input_email
                    ).first()
                if existing_reg:
                    messages.success(request, _('Votre inscription est déjà enregistrée et validée !'))
                    return redirect('event_registration_success', uuid=existing_reg.uuid)

            registration = form.save(commit=False)
            registration.event = event
            
            # Vérifier si pas déjà inscrit
            existing = EventRegistration.objects.filter(
                event=event,
                email__iexact=registration.email.strip()
            ).first()
            
            if existing:
                messages.info(request, _('Vous êtes déjà inscrit à cet événement.'))
                return redirect('event_registration_success', uuid=existing.uuid)
            else:
                registration.is_confirmed = True
                
                # Attribuer et consommer le code d'inscription à usage unique de manière atomique
                with transaction.atomic():
                    if hasattr(form, 'cleaned_code_obj') and form.cleaned_code_obj:
                        code_obj = form.cleaned_code_obj
                        registration.registration_code_entered = code_obj.code
                        registration.save()
                        code_obj.is_used = True
                        code_obj.used_by = registration
                        code_obj.used_at = timezone.now()
                        code_obj.save()
                    else:
                        registration.save()

                messages.success(request, _('Votre inscription a été enregistrée avec succès!'))
                
                # Générer le ticket
                try:
                    generate_ticket(registration)
                except Exception as e:
                    print(f"Erreur génération ticket: {e}")

                # Envoyer notification HTML avec pièces jointes en tâche de fond (asynchrone)
                def _send_reg_email_async(reg_id, ev_id):
                    try:
                        from django.db import connection
                        connection.close()
                        reg = EventRegistration.objects.get(id=reg_id)
                        ev = Event.objects.get(id=ev_id)
                        
                        from django.template.loader import render_to_string
                        from django.core.mail import EmailMultiAlternatives
                        
                        html_content = render_to_string('emails/event_registration_confirmation.html', {
                            'participant_name': reg.nom_prenom,
                            'event_title': ev.title_fr,
                            'event_date': ev.date_event,
                            'event_location': ev.location,
                        })
                        
                        subject = f'Confirmation inscription - {ev.title_fr}'
                        text_content = f"Bonjour {reg.nom_prenom},\n\nVotre inscription à l'événement \"{ev.title_fr}\" a bien été enregistrée.\n\nVous trouverez votre ticket en pièce jointe.\n\nCordialement,\nL'équipe COMS.A.S"
                        
                        from_email = settings.DEFAULT_FROM_EMAIL or settings.EMAIL_HOST_USER
                        email = EmailMultiAlternatives(
                            subject,
                            text_content,
                            from_email,
                            [reg.email],
                        )
                        email.attach_alternative(html_content, "text/html")
                        
                        if reg.ticket_pdf and reg.ticket_pdf.name:
                            try:
                                email.attach_file(reg.ticket_pdf.path)
                            except Exception as file_err:
                                print(f"Ticket file attach error: {file_err}")
                        email.send(fail_silently=True)
                    except Exception as e:
                        print(f"Erreur envoi email async: {e}")

                threading.Thread(target=_send_reg_email_async, args=(registration.id, event.id), daemon=True).start()
                
                return redirect('event_registration_success', uuid=registration.uuid)
    else:
        form = EventRegistrationForm(event=event)
    
    # Participants
    participants = event.eventregistration_set.filter(is_confirmed=True).order_by('nom_prenom')
    
    # Galerie de l'événement (photos et vidéos)
    gallery_media = list(event.gallery_media.all())
    if event.gallery_album:
        for m in event.gallery_album.images.all():
            if m not in gallery_media:
                gallery_media.append(m)

    # Activités rattachées à cet événement
    activities = event.activities.filter(is_active=True).order_by('date_activity')

    # Derniers événements
    recent_events = Event.objects.filter(is_active=True).exclude(pk=event.pk).order_by('-date_event')[:4]

    context = {
        'event': event,
        'form': form,
        'can_register': can_register,
        'participants': participants,
        'gallery_media': gallery_media,
        'images': gallery_media,
        'activities': activities,
        'recent_events': recent_events,
    }
    
    return render(request, 'main/event_detail.html', context)

def verify_ticket(request, uuid=None):
    """
    Vérifie l'authenticité d'un ticket, d'un pass de parrainage (Parrain/Filleul) ou d'une activité via son UUID.
    """
    registration = None
    mentor_pass = None
    mentee_pass = None
    activity_app = None
    valid = None

    if uuid:
        # 1. Ticket événement classique
        registration = EventRegistration.objects.filter(uuid=uuid).first()
        if registration:
            valid = True
        else:
            # 2. Pass Parrain
            mentor_pass = Mentor.objects.filter(uuid=uuid).first()
            if mentor_pass:
                valid = True
            else:
                # 3. Pass Filleul
                mentee_pass = Mentee.objects.filter(uuid=uuid).first()
                if mentee_pass:
                    valid = True
                else:
                    # 4. Candidature / Ticket Activité
                    activity_app = EventActivityApplication.objects.filter(uuid=uuid).first()
                    if activity_app:
                        valid = True
                    else:
                        valid = False

    return render(request, 'main/ticket_verify.html', {
        'registration': registration,
        'mentor_pass': mentor_pass,
        'mentee_pass': mentee_pass,
        'activity_app': activity_app,
        'event': registration.event if registration else None,
        'uuid': uuid,
        'valid': valid
    })

def event_registration_success(request, uuid):
    """Page de confirmation d'inscription à un événement"""
    registration = get_object_or_404(EventRegistration, uuid=uuid)
    context = {
        'event': registration.event,
        'registration': registration
    }
    return render(request, 'main/event_registration_success.html', context)

def gallery(request):
    """Page galerie / multimédia (Albums et Médias d'événements)"""
    albums = GalleryAlbum.objects.all().order_by('-event_date')
    recent_media = Gallery.objects.all().select_related('event', 'album').order_by('-created_at')
    
    paginator = Paginator(albums, 9)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'recent_media': recent_media,
    }
    return render(request, 'main/gallery.html', context)

def gallery_detail(request, pk):
    """Détail d'un album photo"""
    album = get_object_or_404(GalleryAlbum, pk=pk)
    images = album.images.all()
    
    context = {
        'album': album,
        'images': images
    }
    return render(request, 'main/gallery_detail.html', context)

def news(request):
    """Page des actualités"""
    news_list = News.objects.filter(is_published=True)
    
    # Pagination
    paginator = Paginator(news_list, 9)
    page_number = request.GET.get('page')
    news_page = paginator.get_page(page_number)
    
    context = {'news_page': news_page}
    return render(request, 'main/news.html', context)

def news_detail(request, pk):
    """Détail d'une actualité"""
    article = get_object_or_404(News, pk=pk, is_published=True)
    
    # Articles connexes
    related_news = News.objects.filter(
        is_published=True
    ).exclude(pk=pk)[:3]
    
    context = {
        'article': article,
        'related_news': related_news,
    }
    
    return render(request, 'main/news_detail.html', context)



def donations(request):
    """Page des dons officiels à l'association COMSAS (via Freemopay Mobile Money)"""
    from django.db.models import Sum
    confirmed_donations = Donation.objects.filter(is_confirmed=True).order_by('-date_don')
    total_collected = confirmed_donations.aggregate(Sum('montant'))['montant__sum'] or 0
    donor_count = confirmed_donations.count()

    context = {
        'donations': confirmed_donations,
        'total_collected': int(total_collected),
        'donor_count': donor_count,
    }
    return render(request, 'main/donations.html', context)

@csrf_exempt
def initiate_donation(request):
    """Initie un don via Freemopay Mobile Money (MTN / Orange Money)"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Méthode non autorisée'}, status=405)

    try:
        nom_prenom = request.POST.get('nom_prenom', '').strip()
        telephone = request.POST.get('telephone', '').strip()
        email = request.POST.get('email', '').strip()
        montant_str = request.POST.get('montant', '').strip()
        message = request.POST.get('message', '').strip()
        is_public = request.POST.get('is_public') in ['true', 'True', '1', 'on']

        if not nom_prenom:
            return JsonResponse({'success': False, 'error': 'Veuillez renseigner votre nom complet.'})
        
        if not telephone:
            return JsonResponse({'success': False, 'error': 'Veuillez renseigner votre numéro Mobile Money.'})

        try:
            montant = int(montant_str)
            if montant < 100:
                return JsonResponse({'success': False, 'error': 'Le montant minimum est de 100 FCFA.'})
        except (ValueError, TypeError):
            return JsonResponse({'success': False, 'error': 'Veuillez saisir un montant valide.'})

        clean_phone = telephone.replace('+', '').replace(' ', '').replace('-', '')
        if not clean_phone.startswith('237') and len(clean_phone) == 9:
            clean_phone = f"237{clean_phone}"

        external_id = f"COMSASDON-{uuid.uuid4().hex[:10].upper()}"
        donation = Donation.objects.create(
            nom_prenom=nom_prenom,
            telephone=clean_phone,
            email=email if email else None,
            montant=montant,
            message=message,
            is_public=is_public,
            external_id=external_id,
            payment_status='pending'
        )

        service = PropentaPaymentProcessor()
        res = service.initiate_payment(
            amount=montant,
            phone_number=clean_phone,
            description=f"Don COMSAS - {nom_prenom[:30]}",
            external_id=external_id
        )

        if res and res.get('success'):
            donation.freemopay_reference = res.get('reference', '')
            donation.payment_status = 'initiated'
            donation.save()
            return JsonResponse({
                'success': True,
                'external_id': external_id,
                'instructions': res.get('instructions', 'Veuillez valider le débit sur votre téléphone portable.')
            })
        else:
            donation.payment_status = 'failed'
            donation.save()
            raw_err = res.get('error') if res else 'Service de paiement indisponible.'
            error_msg = PropentaPaymentProcessor.translate_error_message(raw_err)
            return JsonResponse({'success': False, 'error': error_msg})

    except Exception as e:
        logger.error(f"[DONATION] Exception initiate_donation: {e}", exc_info=True)
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

def check_donation_status(request, external_id):
    """Vérifie le statut d'un don via polling AJAX"""
    donation = get_object_or_404(Donation, external_id=external_id)

    if donation.is_confirmed:
        return JsonResponse({
            'success': True,
            'status': 'completed',
            'is_confirmed': True,
            'nom_prenom': donation.display_name,
            'montant': int(donation.montant)
        })

    if donation.payment_status in ('initiated', 'pending', 'processing') and donation.freemopay_reference:
        try:
            service = PropentaPaymentProcessor()
            check = service.check_payment_status(donation.freemopay_reference)
            if check.get('success'):
                raw_status = (check.get('status') or '').upper()
                if raw_status in ('SUCCESS', 'PAID', 'COMPLETED', 'SUCCESSFUL'):
                    donation.is_confirmed = True
                    donation.payment_status = 'completed'
                    donation.completed_at = timezone.now()
                    donation.save()
                    return JsonResponse({
                        'success': True,
                        'status': 'completed',
                        'is_confirmed': True,
                        'nom_prenom': donation.display_name,
                        'montant': int(donation.montant)
                    })
                elif raw_status in ('FAILED', 'FAILURE', 'ERROR', 'EXPIRED'):
                    donation.payment_status = 'failed'
                    donation.save()
                    reason = check.get('reason') or PropentaPaymentProcessor.translate_error_message((check.get('data') or {}).get('reason')) or 'Le paiement a échoué. Veuillez vérifier votre solde et réessayer.'
                    return JsonResponse({
                        'success': True,
                        'status': 'failed',
                        'is_confirmed': False,
                        'message': reason
                    })
                elif raw_status in ('CANCELLED', 'CANCELED', 'REJECTED'):
                    donation.payment_status = 'cancelled'
                    donation.save()
                    reason = check.get('reason') or PropentaPaymentProcessor.translate_error_message((check.get('data') or {}).get('reason')) or 'La transaction a été annulée sur votre téléphone.'
                    return JsonResponse({
                        'success': True,
                        'status': 'cancelled',
                        'is_confirmed': False,
                        'message': reason
                    })
        except Exception as e:
            logger.error(f"[DONATION STATUS] Erreur: {e}")

    return JsonResponse({
        'success': True,
        'status': donation.payment_status,
        'is_confirmed': donation.is_confirmed
    })

def contact(request):
    """Page de contact"""
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            contact_message = form.save()
            messages.success(request, _('Votre message a été envoyé avec succès! Nous vous répondrons bientôt.'))
            
            # Envoyer notification par email HTML
            try:
                from django.template.loader import render_to_string
                from django.core.mail import EmailMultiAlternatives
                from django.utils import timezone
                
                html_content = render_to_string('emails/contact_notification.html', {
                    'nom_prenom': contact_message.nom_prenom,
                    'email': contact_message.email,
                    'sujet': contact_message.sujet,
                    'message': contact_message.message,
                    'date_envoi': timezone.now(),
                })
                
                email = EmailMultiAlternatives(
                    f'Nouveau message de contact - {contact_message.sujet}',
                    f'De: {contact_message.nom_prenom} ({contact_message.email})\n\nMessage:\n{contact_message.message}',
                    settings.EMAIL_HOST_USER,
                    [settings.ASSOCIATION_EMAIL],
                )
                email.attach_alternative(html_content, "text/html")
                email.send(fail_silently=True)
            except Exception as e:
                print(f"Erreur envoi email: {e}")
            
            return redirect('contact_success')
    else:
        form = ContactForm()
    
    context = {'form': form}
    return render(request, 'main/contact.html', context)

def contact_success(request):
    """Page de confirmation de contact"""
    return render(request, 'main/contact_success.html')

@csrf_exempt
def whatsapp_redirect(request):
    """Redirection vers WhatsApp"""
    contact_type = request.GET.get('type', 'president')
    message = request.GET.get('message', '')
    
    if contact_type == 'president':
        phone = settings.WHATSAPP_PRESIDENT
    elif contact_type == 'treasurer_mtn':
        phone = settings.WHATSAPP_TREASURER_MTN
    elif contact_type == 'treasurer_orange':
        phone = settings.WHATSAPP_TREASURER_ORANGE
    else:
        phone = settings.WHATSAPP_PRESIDENT
    
    # Nettoyer le numéro de téléphone
    phone = phone.replace('+', '').replace(' ', '').replace('-', '')
    
    whatsapp_url = f"https://wa.me/{phone}"
    if message:
        whatsapp_url += f"?text={message}"
    
    return redirect(whatsapp_url)

def handler404(request, exception=None):
    """Page d'erreur 404 personnalisée"""
    return render(request, '404.html', status=404)


def handler500(request):
    """Page d'erreur 500 personnalisée"""
    return render(request, '500.html', status=500)


# ------------- SPONSORSHIP VIEWS -------------
from .models import SponsorshipSession, Mentor, Mentee
from .forms import MentorRegistrationForm, MenteeRegistrationForm

def sponsorship_home(request):
    """Page d'accueil du parrainage"""
    active_session = SponsorshipSession.objects.filter(is_active=True).first()
    edition = _get_cofesti_edition()
    sp_max = edition.sponsorship_max_places if edition else 350
    sp_mentors = Mentor.objects.filter(role='parrain').count()
    sp_coparrains = Mentor.objects.filter(role='co_parrain').count()
    sp_mentees = Mentee.objects.count()
    sp_total = sp_mentors + sp_coparrains + sp_mentees
    sp_remaining = max(0, sp_max - sp_total)
    sp_percent = min(100, int(round((sp_total / sp_max) * 100))) if sp_max else 0

    context = {
        'active_session': active_session,
        'edition': edition,
        'sp_max': sp_max,
        'sp_total': sp_total,
        'sp_mentors': sp_mentors,
        'sp_coparrains': sp_coparrains,
        'sp_mentees': sp_mentees,
        'sp_remaining': sp_remaining,
        'sp_percent': sp_percent,
    }
    return render(request, 'main/sponsorship/home.html', context)

def list_mentors(request):
    """Liste des parrains (pour information)"""
    mentors = Mentor.objects.filter(session__is_active=True).order_by('specialty', 'first_name')
    return render(request, 'main/sponsorship/mentor_list.html', {'mentors': mentors})

def _get_sponsorship_participant(participant_uuid):
    """Récupère un mentor ou mentee par son UUID"""
    participant = Mentor.objects.filter(uuid=participant_uuid).first()
    role = 'mentor'
    if not participant:
        participant = Mentee.objects.filter(uuid=participant_uuid).first()
        role = 'mentee'
    return participant, role

def register_mentor(request):
    """Inscription Parrain Professionnel ou Académique (Frais de participation: 5 000 FCFA avec Pass Soirée)"""
    active_session = SponsorshipSession.objects.filter(is_active=True).first()
    if not active_session:
        active_session = SponsorshipSession.objects.order_by('-start_date').first()
    if not active_session:
        messages.error(request, _("Aucune session de parrainage n'est active pour le moment."))
        return redirect('sponsorship_home')

    if request.method == 'POST':
        form = MentorRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            existing = Mentor.objects.filter(email=email, session=active_session).first()
            if existing:
                if existing.is_paid:
                    messages.info(request, _("Vous êtes déjà inscrit en tant que Parrain et votre Pass Soirée est validé."))
                    return redirect('sponsorship_success', uuid=existing.uuid)
                else:
                    messages.info(request, _("Votre inscription est en attente de paiement."))
                    return redirect('sponsorship_payment', uuid=existing.uuid)

            mentor = form.save(commit=False)
            mentor.session = active_session
            mentor.amount = Decimal('0.00')
            mentor.pay_later = False
            mentor.is_paid = True
            mentor.payment_status = 'confirmed'
            mentor.paid_at = timezone.now()
            mentor.transaction_id = f"SPONSOR-PARRAIN-GRATUIT-{uuid.uuid4().hex[:10].upper()}"
            mentor.save()
            from .utils import generate_sponsorship_pass, send_sponsorship_pass_email
            try:
                generate_sponsorship_pass(mentor)
                send_sponsorship_pass_email(mentor)
            except Exception:
                pass
            messages.success(request, _("Félicitations %(name)s ! Votre inscription est GRATUITE (0 FCFA) et immédiatement validée. Votre Pass VIP s'affiche ci-dessous et une copie PDF a été envoyée à %(email)s.") % {'name': mentor.first_name, 'email': mentor.email})
            return redirect('sponsorship_success', uuid=mentor.uuid)
        else:
            messages.error(request, _("Veuillez corriger les erreurs indiquées dans le formulaire, notamment la photo portrait obligatoire."))
    else:
        initial_role = request.GET.get('role', 'parrain')
        if initial_role not in ('parrain', 'co_parrain'):
            initial_role = 'parrain'
        form = MentorRegistrationForm(initial={'role': initial_role})

    return render(request, 'main/sponsorship/register_mentor.html', {'form': form, 'session': active_session, 'selected_role': request.POST.get('role') or request.GET.get('role', 'parrain')})

def register_mentee(request):
    """Inscription Filleul (Frais de participation: 5 000 FCFA avec Pass Soirée)"""
    active_session = SponsorshipSession.objects.filter(is_active=True).first()
    if not active_session:
        active_session = SponsorshipSession.objects.order_by('-start_date').first()
    if not active_session:
        messages.error(request, _("Aucune session de parrainage n'est active pour le moment."))
        return redirect('sponsorship_home')

    if request.method == 'POST':
        form = MenteeRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            email = form.cleaned_data.get('email')
            existing = Mentee.objects.filter(email=email, session=active_session).first()
            if existing:
                if existing.is_paid or existing.pay_later:
                    messages.info(request, _("Vous êtes déjà inscrit en tant que Filleul. Voici votre Pass Soirée officiel."))
                    return redirect('sponsorship_success', uuid=existing.uuid)
                else:
                    messages.info(request, _("Votre inscription est en attente de paiement."))
                    return redirect('sponsorship_payment', uuid=existing.uuid)

            pay_later = form.cleaned_data.get('pay_later', False)
            mentee = form.save(commit=False)
            mentee.session = active_session
            mentee.amount = Decimal('5000.00')
            mentee.pay_later = pay_later
            mentee.transaction_id = f"SPONSORPAY-FILLEUL-{uuid.uuid4().hex[:10].upper()}"

            if pay_later:
                mentee.is_paid = False
                mentee.payment_status = 'pay_later'
                mentee.save()
                from .utils import generate_sponsorship_pass, send_sponsorship_pass_email
                try:
                    generate_sponsorship_pass(mentee)
                    send_sponsorship_pass_email(mentee)
                except Exception:
                    pass
                messages.success(request, _("Félicitations %(name)s ! Votre Pass Filleul (« Payer plus tard ») s'affiche ci-dessous et une copie PDF a été envoyée à %(email)s.") % {'name': mentee.first_name, 'email': mentee.email})
                return redirect('sponsorship_success', uuid=mentee.uuid)
            else:
                mentee.payment_status = 'pending'
                mentee.is_paid = False
                mentee.save()
                messages.success(request, _("Félicitations %(name)s ! Votre candidature de Filleul a été enregistrée. Finalisez votre paiement de 5 000 FCFA pour activer votre Pass Soirée et être intégré à l'algorithme d'affectation.") % {'name': mentee.first_name})
                return redirect('sponsorship_payment', uuid=mentee.uuid)
        else:
            messages.error(request, _("Veuillez corriger les erreurs indiquées dans le formulaire, notamment la photo portrait obligatoire."))
    else:
        form = MenteeRegistrationForm()

    return render(request, 'main/sponsorship/register_mentee.html', {'form': form, 'session': active_session})

def sponsorship_payment(request, uuid):
    """Page de paiement Mobile Money sécurisé pour le parrainage (5 000 F Parrain, 10 000 F Filleul)"""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        messages.error(request, _("Inscription de parrainage introuvable ou expirée."))
        return redirect('sponsorship_home')

    if participant.is_paid:
        messages.info(request, _("Votre paiement est déjà validé et votre Pass Soirée est disponible."))
        return redirect('sponsorship_success', uuid=participant.uuid)

    amount = int(participant.amount) if participant.amount else (0 if role == 'mentor' else 5000)

    if request.method == 'POST':
        phone = request.POST.get('phone', '').strip()
        if phone:
            participant.phone = phone
            participant.save(update_fields=['phone'])
        else:
            phone = participant.phone

        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        res = processor.process_sponsorship_payment(participant, phone=phone)

        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')
        if is_ajax:
            return JsonResponse(res)

        if res.get('success'):
            messages.info(request, res.get('message', _("Une notification de paiement a été envoyée sur votre téléphone. Composez votre code secret.")))
        else:
            messages.warning(request, _("Échec de l'initialisation du paiement : %(err)s") % {'err': res.get('error', _("Erreur réseau"))})

    context = {
        'participant': participant,
        'role': role,
        'amount': amount,
        'session': participant.session,
    }
    return render(request, 'main/sponsorship/payment.html', context)

def sponsorship_payment_status(request, uuid):
    """Vérification AJAX du statut de paiement de parrainage (Polling)"""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        return JsonResponse({'success': False, 'error': 'Participant introuvable'}, status=404)

    if not participant.is_paid and participant.payment_status in ('pending', 'processing') and participant.payment_reference:
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        vote_like = type('Obj', (object,), {
            'transaction_id': participant.transaction_id,
            'payment_reference': participant.payment_reference,
            'phone': participant.phone
        })()
        check = processor.verify_payment_status(vote_like)
        if check.get('success') and check.get('status') == 'completed':
            processor.confirm_sponsorship_payment(participant)
            participant.refresh_from_db()

    redirect_url = reverse('sponsorship_success', kwargs={'uuid': participant.uuid}) if participant.is_paid else ''
    
    return JsonResponse({
        'is_paid': participant.is_paid,
        'payment_status': participant.payment_status,
        'transaction_id': participant.transaction_id,
        'name': f"{participant.first_name} {participant.last_name}",
        'redirect_url': redirect_url,
    })

def sponsorship_payment_cancel(request, uuid):
    """Annulation d'un paiement en attente"""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        return redirect('sponsorship_home')
    if not participant.is_paid:
        participant.payment_status = 'cancelled'
        participant.save(update_fields=['payment_status'])
        messages.info(request, _("Le paiement a été annulé. Vous pouvez relancer la transaction à tout moment pour activer votre pass."))
    return redirect('sponsorship_payment', uuid=participant.uuid)

def sponsorship_success(request, uuid=None):
    """Confirmation finale, affichage du Pass officiel avec QR Code et statut d'affectation"""
    if not uuid:
        return render(request, 'main/sponsorship/success.html', {})
        
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        messages.error(request, _("Participant introuvable."))
        return redirect('sponsorship_home')

    if not participant.is_paid and not getattr(participant, 'pay_later', False):
        messages.warning(request, _("Veuillez d'abord finaliser votre paiement pour obtenir votre Pass officiel."))
        return redirect('sponsorship_payment', uuid=participant.uuid)

    if not participant.ticket_pdf or not participant.qr_code:
        from .utils import generate_sponsorship_pass
        try:
            generate_sponsorship_pass(participant)
            participant.refresh_from_db()
        except Exception:
            pass

    match = None
    matches = []
    if role == 'mentor':
        matches = Match.objects.filter(mentor=participant)
    else:
        match = Match.objects.filter(mentee=participant).first()

    context = {
        'participant': participant,
        'role': role,
        'match': match,
        'matches': matches,
        'session': participant.session,
    }
    return render(request, 'main/sponsorship/success.html', context)

def sponsorship_my_match(request, uuid):
    """Espace personnel pour voir son Parrain ou son/ses Filleul(s) (Maximum 2 filleuls par parrain)"""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        messages.error(request, _("Participant introuvable."))
        return redirect('sponsorship_home')

    if not participant.is_paid:
        messages.warning(request, _("Veuillez d'abord valider votre participation pour consulter votre binôme."))
        return redirect('sponsorship_payment', uuid=participant.uuid)

    matches = []
    mentees = []
    mentor = None

    if role == 'mentor':
        matches = Match.objects.filter(mentor=participant).select_related('mentee')
        mentees = [m.mentee for m in matches]
    else:
        m = Match.objects.filter(mentee=participant).select_related('mentor').first()
        if m:
            matches = [m]
            mentor = m.mentor

    context = {
        'participant': participant,
        'role': role,
        'matches': matches,
        'mentees': mentees,
        'mentor': mentor,
        'session': participant.session,
    }
    return render(request, 'main/sponsorship/my_match.html', context)

def sponsorship_download_pass(request, uuid):
    """Téléchargement direct du PDF du Pass Soirée de Gala avec QR code (régénéré à jour)."""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        raise Http404(_("Pass introuvable."))
    from .utils import generate_sponsorship_pass
    generate_sponsorship_pass(participant)
    participant.refresh_from_db()
    if participant.ticket_pdf:
        safe_first = (participant.first_name or "Invite").replace(" ", "_")
        safe_last = (participant.last_name or "COMSAS").replace(" ", "_")
        return FileResponse(
            participant.ticket_pdf.open('rb'),
            content_type='application/pdf',
            filename=f"Pass_Gala_COFESTI_2026_{safe_first}_{safe_last}.pdf",
        )
    raise Http404(_("Fichier de pass introuvable."))

    if participant.is_paid:
        messages.info(request, _("Votre paiement est déjà validé et votre Pass Soirée est disponible."))
        return redirect('sponsorship_success', uuid=participant.uuid)

    amount = int(participant.amount) if participant.amount else (0 if role == 'mentor' else 5000)

    if request.method == 'POST':
        phone = request.POST.get('phone', '').strip()
        if phone:
            participant.phone = phone
            participant.save(update_fields=['phone'])
        else:
            phone = participant.phone

        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        res = processor.process_sponsorship_payment(participant, phone=phone)

        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')
        if is_ajax:
            return JsonResponse(res)

        if res.get('success'):
            messages.info(request, res.get('message', _("Une notification de paiement a été envoyée sur votre téléphone. Composez votre code secret.")))
        else:
            messages.warning(request, _("Échec de l'initialisation du paiement : %(err)s") % {'err': res.get('error', _("Erreur réseau"))})

    context = {
        'participant': participant,
        'role': role,
        'amount': amount,
        'session': participant.session,
    }
    return render(request, 'main/sponsorship/payment.html', context)

def sponsorship_payment_status(request, uuid):
    """Vérification AJAX du statut de paiement de parrainage (Polling)"""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        return JsonResponse({'success': False, 'error': 'Participant introuvable'}, status=404)

    if not participant.is_paid and participant.payment_status in ('pending', 'processing') and participant.payment_reference:
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        vote_like = type('Obj', (object,), {
            'transaction_id': participant.transaction_id,
            'payment_reference': participant.payment_reference,
            'phone': participant.phone
        })()
        check = processor.verify_payment_status(vote_like)
        if check.get('success') and check.get('status') == 'completed':
            processor.confirm_sponsorship_payment(participant)
            participant.refresh_from_db()

    redirect_url = reverse('sponsorship_success', kwargs={'uuid': participant.uuid}) if participant.is_paid else ''
    
    return JsonResponse({
        'is_paid': participant.is_paid,
        'payment_status': participant.payment_status,
        'transaction_id': participant.transaction_id,
        'name': f"{participant.first_name} {participant.last_name}",
        'redirect_url': redirect_url,
    })

def sponsorship_payment_cancel(request, uuid):
    """Annulation d'un paiement en attente"""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        return redirect('sponsorship_home')
    if not participant.is_paid:
        participant.payment_status = 'cancelled'
        participant.save(update_fields=['payment_status'])
        messages.info(request, _("Le paiement a été annulé. Vous pouvez relancer la transaction à tout moment pour activer votre pass."))
    return redirect('sponsorship_payment', uuid=participant.uuid)

def sponsorship_success(request, uuid=None):
    """Confirmation finale, affichage du Pass officiel avec QR Code et statut d'affectation"""
    if not uuid:
        return render(request, 'main/sponsorship/success.html', {})
        
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        messages.error(request, _("Participant introuvable."))
        return redirect('sponsorship_home')

    if not participant.is_paid and not getattr(participant, 'pay_later', False):
        messages.warning(request, _("Veuillez d'abord finaliser votre paiement pour obtenir votre Pass officiel."))
        return redirect('sponsorship_payment', uuid=participant.uuid)

    if not participant.ticket_pdf or not participant.qr_code:
        from .utils import generate_sponsorship_pass
        try:
            generate_sponsorship_pass(participant)
            participant.refresh_from_db()
        except Exception:
            pass

    match = None
    matches = []
    if role == 'mentor':
        matches = Match.objects.filter(mentor=participant)
    else:
        match = Match.objects.filter(mentee=participant).first()

    context = {
        'participant': participant,
        'role': role,
        'match': match,
        'matches': matches,
        'session': participant.session,
    }
    return render(request, 'main/sponsorship/success.html', context)

def sponsorship_my_match(request, uuid):
    """Espace personnel pour voir son Parrain ou son/ses Filleul(s) (Maximum 2 filleuls par parrain)"""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        messages.error(request, _("Participant introuvable."))
        return redirect('sponsorship_home')

    if not participant.is_paid:
        messages.warning(request, _("Veuillez d'abord valider votre participation pour consulter votre binôme."))
        return redirect('sponsorship_payment', uuid=participant.uuid)

    matches = []
    mentees = []
    mentor = None

    if role == 'mentor':
        matches = Match.objects.filter(mentor=participant).select_related('mentee')
        mentees = [m.mentee for m in matches]
    else:
        m = Match.objects.filter(mentee=participant).select_related('mentor').first()
        if m:
            matches = [m]
            mentor = m.mentor

    context = {
        'participant': participant,
        'role': role,
        'matches': matches,
        'mentees': mentees,
        'mentor': mentor,
        'session': participant.session,
    }
    return render(request, 'main/sponsorship/my_match.html', context)

def sponsorship_download_pass(request, uuid):
    """Téléchargement direct du PDF du Pass Soirée de Gala avec QR code (régénéré à jour)."""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        raise Http404(_("Pass introuvable."))
    from .utils import generate_sponsorship_pass
    generate_sponsorship_pass(participant)
    participant.refresh_from_db()
    if participant.ticket_pdf:
        safe_first = (participant.first_name or "Invite").replace(" ", "_")
        safe_last = (participant.last_name or "COMSAS").replace(" ", "_")
        return FileResponse(
            participant.ticket_pdf.open('rb'),
            content_type='application/pdf',
            filename=f"Pass_Gala_COFESTI_2026_{safe_first}_{safe_last}.pdf",
        )
    raise Http404(_("Fichier de pass introuvable."))

def sponsorship_resend_pass_email(request, uuid):
    """Renvoie une copie PDF du Pass Soirée de Gala par e-mail au participant."""
    participant, role = _get_sponsorship_participant(uuid)
    if not participant:
        messages.error(request, _("Participant introuvable."))
        return redirect('sponsorship_home')
    from .utils import send_sponsorship_pass_email
    send_sponsorship_pass_email(participant)
    messages.success(request, _("Une copie PDF de votre Pass VIP Gala vient d'être renvoyée à %(email)s !") % {'email': participant.email})
    return redirect('sponsorship_success', uuid=participant.uuid)

def list_mentors(request):
    """Liste publique des parrains"""
    active_session = SponsorshipSession.objects.filter(is_active=True).first()
    
    mentors = Mentor.objects.filter(session=active_session).order_by('first_name')
    specialty = request.GET.get('specialty')
    
    if specialty:
        mentors = mentors.filter(specialty=specialty)
        
    context = {
        'mentors': mentors,
        'specialties': Mentor.SPECIALTY_CHOICES,
        'current_specialty': specialty,
        'session': active_session,
    }
    return render(request, 'main/sponsorship_mentors.html', context)

def list_matches(request):
    """Liste publique des binômes (Matches)"""
    active_session = SponsorshipSession.objects.filter(is_active=True).first()
    
    matches = Match.objects.filter(
        session=active_session, 
        is_active=True
    ).select_related('mentor', 'mentee').order_by('mentor__first_name')
    
    context = {
        'matches': matches,
        'session': active_session,
    }
    return render(request, 'main/sponsorship_matches.html', context)


# ============= SYSTÈME DE VOTE (CONCOURS) =============

def contest_list(request):
    """Liste des concours"""
    active_contests = Contest.objects.filter(is_active=True).order_by('-start_date')
    past_contests = Contest.objects.filter(is_active=False).order_by('-end_date')
    
    context = {
        'active_contests': active_contests,
        'past_contests': past_contests,
    }
    return render(request, 'main/contests/list.html', context)

def contest_detail(request, slug):
    """Page de détail d'un concours et vote"""
    contest = get_object_or_404(Contest, slug=slug)
    candidates = contest.candidates.filter(status='approved').order_by('-votes_count', 'name')
    
    # Statistics Calculation
    total_votes = sum(c.votes_count for c in candidates)
    
    # Prepare Chart Data
    chart_labels = []
    chart_data = []
    
    for candidate in candidates:
        if total_votes > 0:
            candidate.percentage = round((candidate.votes_count / total_votes) * 100, 1)
        else:
            candidate.percentage = 0
            
        chart_labels.append(candidate.name)
        chart_data.append(candidate.votes_count)
    
    # Vérifier si l'utilisateur a déjà voté (ou si le vote est checké via IP/Matricule dans la vue AJAX, ici c'est pour l'affichage)
    # On garde la logique simple : si session_key a voté
    has_voted = False
    if contest.is_open():
        ip = get_client_ip(request)
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
            
        # Check basic uniqueness via Session/IP purely for UI state (button disabled)
        # Note: True security is in the POST view with Matricule
        has_voted = Vote.objects.filter(
            contest=contest,
            ip_address=ip,
            session_key=session_key
        ).exists()
    
    context = {
        'contest': contest,
        'candidates': candidates,
        'has_voted': has_voted,
        'total_votes': total_votes,
        'chart_labels': json.dumps(chart_labels),
        'chart_data': json.dumps(chart_data),
    }
    return render(request, 'main/contests/detail.html', context)

@csrf_exempt
def vote_candidate(request, contest_slug, candidate_id):
    """Traitement du vote (AJAX) - Sécurisé par Email et Matricule"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)
        
    try:
        data = json.loads(request.body)
        email = data.get('email')
        matricule = data.get('matricule')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Données invalides'}, status=400)

    if not email or not matricule:
        return JsonResponse({'error': 'Veuillez saisir votre email et votre matricule.'}, status=400)

    # Nettoyage
    email = email.lower().strip()
    matricule = matricule.upper().strip()

    contest = get_object_or_404(Contest, slug=contest_slug)
    candidate = get_object_or_404(Candidate, pk=candidate_id, contest=contest)
    
    # 1. Vérifier si le concours est ouvert
    if not contest.is_open():
        return JsonResponse({'error': 'Le vote est clos pour ce concours (Date expirée ou inactif).'}, status=403)
        
    # 2. VÉRIFICATION DU MEMBRE
    # RETIRÉ: Le vote est ouvert à tous les étudiants, pas seulement les membres inscrits.
    # On vérifie uniquement l'unicité du vote ci-dessous.

    # 3. VÉRIFICATION DOUBLE VOTE
    # Par Email
    if Vote.objects.filter(contest=contest, voter_email=email).exists():
        return JsonResponse({'error': 'Vous avez déjà voté pour ce concours (Email utilisé).'}, status=403)
        
    # Par Matricule
    if Vote.objects.filter(contest=contest, voter_matricule=matricule).exists():
        return JsonResponse({'error': 'Ce matricule a déjà servi à voter pour ce concours.'}, status=403)

    # 4. Enregistrer le vote
    ip = get_client_ip(request)
    session_key = request.session.session_key
    if not session_key:
        request.session.create()
        session_key = request.session.session_key

    Vote.objects.create(
        contest=contest,
        candidate=candidate,
        ip_address=ip,
        session_key=session_key,
        voter_email=email,
        voter_matricule=matricule,
        user_agent=request.META.get('HTTP_USER_AGENT', '')
    )
    
    # 5. Mettre à jour le compteur (denormalized)
    candidate.votes_count += 1
    candidate.save()
    
    return JsonResponse({'success': True, 'new_count': candidate.votes_count})

def get_client_ip(request):
    """Récupère l'IP du client"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

# =============================================================================
# NOUVELLES VUES (REQ 2026-02-12)
# =============================================================================

from .models import RequestDocument, Professor, Classroom, Delegate, BlogArticle, PastPresident

def request_documents(request):
    """Liste des modèles de requêtes"""
    documents = RequestDocument.objects.all().order_by('title')
    
    # Filtrer par type si demandé
    doc_type = request.GET.get('type')
    if doc_type:
        documents = documents.filter(doc_type=doc_type)
        
    context = {
        'documents': documents,
        'current_type': doc_type,
    }
    return render(request, 'main/requests/list.html', context)

def download_document(request, pk):
    """Télécharger un document et incrémenter le compteur"""
    document = get_object_or_404(RequestDocument, pk=pk)
    document.downloads_count += 1
    document.save()
    
    if document.file:
        return redirect(document.file.url)
    return redirect('request_documents')

def department_professors(request):
    """Liste des enseignants"""
    professors = Professor.objects.filter(is_active=True).order_by('name')
    context = {'professors': professors}
    return render(request, 'main/department/professors.html', context)

def department_classrooms(request):
    """Liste des salles de cours"""
    classrooms = Classroom.objects.all().order_by('name')
    context = {'classrooms': classrooms}
    return render(request, 'main/department/classrooms.html', context)

def department_delegates(request):
    """Liste des délégués"""
    delegates = Delegate.objects.all().order_by('level', 'name')
    
    # Regrouper par niveau pour l'affichage
    # Ou on peut le faire dans le template avec {% regroup %}
    
    context = {'delegates': delegates}
    return render(request, 'main/department/delegates.html', context)

def blog_list(request):
    """Liste des articles de blog"""
    articles_list = BlogArticle.objects.filter(is_published=True).order_by('-published_at')
    
    # Filtrer par catégorie
    category = request.GET.get('category')
    if category:
        articles_list = articles_list.filter(category=category)
    
    # Pagination
    paginator = Paginator(articles_list, 6)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'current_category': category,
        'categories': BlogArticle.CATEGORIES,
    }
    return render(request, 'main/blog/list.html', context)

def blog_detail(request, slug):
    """Détail d'un article de blog"""
    article = get_object_or_404(BlogArticle, slug=slug, is_published=True)
    
    # Incrémenter les vues (simple)
    # Idéalement utiliser session pour éviter doublons
    session_key = f'viewed_article_{article.pk}'
    if not request.session.get(session_key, False):
        article.views_count += 1
        article.save()
        request.session[session_key] = True
    
    # Articles similaires
    related_articles = BlogArticle.objects.filter(
        category=article.category, 
        is_published=True
    ).exclude(pk=article.pk)[:3]
    
    context = {
        'article': article,
        'related_articles': related_articles,
    }
    return render(request, 'main/blog/detail.html', context)

@csrf_exempt
def like_article(request, slug):
    """J'aime un article (AJAX)"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)
    
    article = get_object_or_404(BlogArticle, slug=slug)
    
    # Simple suppression de doublon par session
    session_key = f'liked_article_{article.pk}'
    if not request.session.get(session_key, False):
        article.likes_count += 1
        article.save()
        request.session[session_key] = True
        return JsonResponse({'success': True, 'likes_count': article.likes_count})
    
    return JsonResponse({'success': False, 'error': 'Vous avez déjà aimé cet article.'})

def download_ticket(request, uuid):
    """Télécharger le ticket PDF"""
    registration = get_object_or_404(EventRegistration, uuid=uuid)
    if registration.ticket_pdf:
        response = FileResponse(registration.ticket_pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="ticket_{registration.event.id}.pdf"'
        return response
    else:
        # Regenerate if missing
        try:
            generate_ticket(registration)
            return redirect('download_ticket', uuid=uuid)
        except:
            raise Http404("Ticket introuvable")


def archives_list(request):
    """Page des archives (PV, documents)"""
    # Filtres
    selected_level = request.GET.get('level')
    selected_year = request.GET.get('year')
    category_filter = request.GET.get('category')
    
    archives = Archive.objects.all().order_by('-academic_year', '-created_at')
    
    if selected_level:
        archives = archives.filter(level=selected_level)
    
    if selected_year:
        archives = archives.filter(academic_year=selected_year)
        
    if category_filter:
        archives = archives.filter(category=category_filter)
        
    # Listes pour les filtres
    years = Archive.objects.values_list('academic_year', flat=True).distinct().order_by('-academic_year')
    
    context = {
        'archives': archives,
        'level_choices': Archive.LEVEL_CHOICES,
        'category_choices': Archive.CATEGORY_CHOICES,
        'available_years': years,
        'selected_level': selected_level,
        'selected_year': selected_year,
        'selected_category': category_filter,
    }
    return render(request, 'main/archives.html', context)

def archive_detail(request, slug):
    """Détail d'une archive"""
    archive = get_object_or_404(Archive, slug=slug)
    
    # Incrémenter les vues (si pas déjà vu dans cette session)
    session_key = f'viewed_archive_{archive.pk}'
    if not request.session.get(session_key, False):
        archive.views_count += 1
        archive.save()
        request.session[session_key] = True
    
    # Gestion des commentaires (POST)
    if request.method == 'POST':
        author_name = request.POST.get('author_name', 'Étudiant Anonyme').strip() or 'Étudiant Anonyme'
        content = request.POST.get('content', '').strip()
        
        if content:
            ArchiveComment.objects.create(
                archive=archive,
                author_name=author_name,
                content=content
            )
            messages.success(request, "Merci ! Votre commentaire a été ajouté.")
            return redirect('archive_detail', slug=slug)
            
    comments = archive.comments.all().order_by('-created_at')
    
    # Archives similaires (même niveau)
    related_archives = Archive.objects.filter(
        level=archive.level
    ).exclude(pk=archive.pk)[:3]
    
    context = {
        'archive': archive,
        'comments': comments,
        'related_archives': related_archives,
        'is_liked': request.session.get(f'liked_archive_{archive.pk}', False)
    }
    return render(request, 'main/archive_detail.html', context)

@csrf_exempt
def archive_like(request, slug):
    """Liker une archive (AJAX)"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)
    
    try:
        archive = get_object_or_404(Archive, slug=slug)
        
        session_key = f'liked_archive_{archive.pk}'
        if not request.session.get(session_key, False):
            archive.likes_count += 1
            archive.save()
            request.session[session_key] = True
            return JsonResponse({'success': True, 'likes_count': archive.likes_count, 'liked': True})
        
        return JsonResponse({'success': False, 'error': 'Vous avez déjà aimé ce document.', 'liked': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})

@login_required
def archive_download(request, slug):
    """Télécharger et compter"""
    archive = get_object_or_404(Archive, slug=slug, is_published=True)
    archive.downloads_count += 1
    archive.save()
    
    return redirect(archive.file.url)

def president_list(request):
    """Liste de tous les présidents"""
    presidents = PastPresident.objects.all().order_by('-mandate_start')
    
    context = {
        'presidents': presidents,
    }
    return render(request, 'main/president_list.html', context)

def president_detail(request, president_id):
    """Détail d'un président spécifique"""
    president = get_object_or_404(PastPresident, id=president_id)
    
    context = {
        'president': president,
    }
    return render(request, 'main/president_detail.html', context)


# =============================================================================
# J.U.IN 2026, VIEWS
# =============================================================================
from .models import JUINEdition, JUINCommission, JUINCommissionApplication, JUINActivity, JUINDonation
from .forms import JUINCommissionApplicationForm, JUINDonationForm


def juin_page(request):
    """Méga-page publique du J.U.IN 2026"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    
    commissions = []
    activities = []
    donations = []
    total_raised = 0
    stats = {}

    if edition:
        commissions = edition.commissions.all().prefetch_related(
            'applications'
        ).order_by('order')
        activities = edition.activities.all().order_by('date_activity')
        donations = edition.donations.filter(is_confirmed=True).order_by('-date_don')
        total_raised = sum(d.montant for d in donations)
        stats = {
            'total_applications': JUINCommissionApplication.objects.filter(
                commission__edition=edition
            ).count(),
            'approved_members': JUINCommissionApplication.objects.filter(
                commission__edition=edition, statut='approved'
            ).count(),
            'total_activities': activities.count(),
            'total_donors': donations.count(),
        }

    # Historical editions for timeline (static data from document)
    historical_editions = [
        {'num': '1ère', 'year': 2004, 'note': 'Édition inaugurale'},
        {'num': '4ème', 'year': 2007, 'budget': '8M', 'note': 'Édition marquante'},
        {'num': '5ème', 'year': 2008, 'budget': '26M', 'note': ''},
        {'num': '7ème', 'year': 2010, 'budget': '6M', 'note': 'Orange Cameroun partenaire'},
        {'num': '12ème', 'year': 2015, 'budget': '3M', 'note': 'KIRO\'O GAMES'},
        {'num': '16ème', 'year': 2019, 'budget': '4M', 'note': 'Orange, EU, Innovoft'},
        {'num': '17ème', 'year': 2022, 'budget': '-', 'note': 'Reprise post-COVID'},
        {'num': '18ème', 'year': 2023, 'budget': '4M', 'note': 'Togettech, Women Techmakers, FNE'},
        {'num': '19ème', 'year': 2024, 'budget': '10M+', 'note': 'Togettech, AmphiMil, CAYSTI, IAC'},
        {'num': '20ème', 'year': 2026, 'budget': '?', 'note': 'Édition actuelle'},
    ]

    # Dynamic data for partners
    institutions = []
    competitions = []
    if edition:
        institutions = edition.sponsors.filter(tier='institution', statut='approved').order_by('order')
        competitions = edition.competitions.all().order_by('name')

    context = {
        'edition': edition,
        'commissions': commissions, # Changed to show all as implied by user
        'activities': activities[:3],
        'institutions': institutions,
        'competitions': competitions,
        'total_raised': total_raised,
        'stats': stats,
        'historical_editions': historical_editions,
        'apply_form': JUINCommissionApplicationForm(edition=edition) if edition else None,
        'donate_form': JUINDonationForm(),
    }
    return render(request, 'main/juin.html', context)


def juin_commissions_list(request):
    """Page listant toutes les commissions du J.U.IN 2026"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    commissions = []
    if edition:
        commissions = edition.commissions.all().prefetch_related('applications').order_by('order')
    
    return render(request, 'main/juin_commissions.html', {
        'edition': edition,
        'commissions': commissions,
        'apply_form': JUINCommissionApplicationForm(edition=edition) if edition else None,
    })


def juin_apply_commission(request):
    """POST: soumettre une candidature à une commission"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    if not edition:
        messages.error(request, "Aucune édition active du J.U.IN pour le moment.")
        return redirect('juin')

    if not edition.applications_open:
        messages.error(request, "Les inscriptions aux commissions sont fermées pour cette édition.")
        return redirect('juin')

    if request.method == 'POST':
        form = JUINCommissionApplicationForm(request.POST, request.FILES, edition=edition)
        if form.is_valid():
            application = form.save(commit=False)
            application.save()

            # Send confirmation email to applicant
            try:
                from django.template.loader import render_to_string
                from django.core.mail import EmailMultiAlternatives
                from django.utils.html import strip_tags

                html = render_to_string('emails/juin_application_received.html', {
                    'nom_prenom': application.nom_prenom,
                    'commission_name': application.commission.name,
                    'commission_code': application.commission.code,
                    'etablissement': application.get_etablissement_display(),
                    'niveau': application.niveau,
                })
                email_msg = EmailMultiAlternatives(
                    subject=f'[J.U.IN 2026] Candidature reçue, {application.commission.code}',
                    body=strip_tags(html),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[application.email],
                )
                email_msg.attach_alternative(html, 'text/html')
                email_msg.send(fail_silently=True)

                # Notify admin
                admin_msg = EmailMultiAlternatives(
                    subject=f'[J.U.IN] Nouvelle candidature, {application.nom_prenom} → {application.commission.code}',
                    body=f"Candidat: {application.nom_prenom}\nEmail: {application.email}\nCommission: {application.commission.name}\nÉtablissement: {application.get_etablissement_display()}\nNiveau: {application.niveau}\n\nMotivation: {application.motivation}",
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[settings.ASSOCIATION_EMAIL],
                )
                admin_msg.send(fail_silently=True)
            except Exception as e:
                print(f"[J.U.IN Apply] Email error: {e}")

            messages.success(request, "Votre candidature a été envoyée avec succès ! Vous recevrez un email de confirmation.")
            return redirect('juin_apply_success')
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire.")
    else:
        form = JUINCommissionApplicationForm(edition=edition)

    # Re-render page with form errors
    commissions = edition.commissions.all().prefetch_related('applications').order_by('order')
    activities = edition.activities.all().order_by('date_activity')
    donations = edition.donations.filter(is_confirmed=True).order_by('-date_don')
    total_raised = sum(d.montant for d in donations)
    context = {
        'edition': edition,
        'commissions': commissions,
        'activities': activities,
        'donations': donations,
        'total_raised': total_raised,
        'apply_form': form,
        'donate_form': JUINDonationForm(),
        'scroll_to_form': True,
    }
    return render(request, 'main/juin.html', context)


def juin_apply_success(request):
    """Page de confirmation de candidature J.U.IN"""
    return render(request, 'main/juin_apply_success.html')


def juin_donate(request):
    """POST: soumettre un don et initier le paiement FreemoPay"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    if not edition or not edition.donations_open:
        messages.error(request, "Les dons ne sont pas disponibles pour le moment.")
        return redirect('juin')

    if request.method == 'POST':
        form = JUINDonationForm(request.POST)
        if form.is_valid():
            donation = form.save(commit=False)
            donation.edition = edition
            
            # Si paiement Mobile Money, on initie FreemoPay
            if donation.type_paiement in ('mtn', 'orange'):
                import uuid
                external_id = f"JUINDON-{uuid.uuid4()}"
                donation.external_id = external_id
                donation.save()
                
                service = PropentaPaymentProcessor()
                res = service.initiate_payment(
                    amount=donation.montant,
                    phone_number=donation.telephone,
                    description=f"Don JUIN 2026 - {donation.nom_prenom}",
                    external_id=external_id
                )
                
                if res and res.get('success'):
                    donation.freemopay_reference = res.get('reference')
                    donation.payment_status = 'initiated'
                    donation.save()
                    
                    messages.success(request, f"Paiement initié ! {res.get('instructions')}")
                    return render(request, 'main/juin_payment_waiting.html', {
                        'donation': donation,
                        'instructions': res.get('instructions')
                    })
                elif res:
                    messages.error(request, f"Erreur FreemoPay: {res.get('error')}")
                else:
                    messages.error(request, "Erreur de connexion au service de paiement.")
                    donation.payment_status = 'failed'
                    donation.save()
                    return redirect('juin_donate')
            else:
                # Autres modes (espèces...) -> confirmation manuelle par admin
                donation.save()
                messages.success(request, "Merci pour votre promesse de don ! Nous vous contacterons pour finaliser.")
                return redirect('juin')
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire de don.")
            return redirect('juin_donate')
    
    # GET: Render the dedicated donation page
    donations = edition.donations.filter(is_confirmed=True).order_by('-date_don') if edition else []
    total_raised = sum(d.montant for d in donations)
    
    return render(request, 'main/juin_donate.html', {
        'edition': edition,
        'donate_form': JUINDonationForm(),
        'donations': donations,
        'total_raised': total_raised,
    })


@csrf_exempt
def juin_payment_webhook(request):
    """Webhook pour recevoir les notifications de paiement FreemoPay"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            reference = data.get('reference')
            status = data.get('status')
            external_id = data.get('externalId')
            
            import logging
            logger = logging.getLogger(__name__)
            logger.info(f"[FREEMOPAY WEBHOOK] Ref: {reference}, Status: {status}, ExternalId: {external_id}")
            
            from .models import JUINDonation
            donation = JUINDonation.objects.filter(external_id=external_id).first()
            if donation:
                if status in ('SUCCESS', 'COMPLETED', 'PAID', 'SUCCESSFUL'):
                    donation.is_confirmed = True
                    donation.payment_status = 'completed'
                    donation.save()
                    logger.info(f"[FREEMOPAY WEBHOOK] Don confirmé pour {donation.nom_prenom}")
                elif status in ('FAILED', 'FAILURE', 'ERROR', 'EXPIRED'):
                    donation.payment_status = 'failed'
                    donation.save()
                elif status in ('CANCELLED', 'CANCELED'):
                    donation.payment_status = 'cancelled'
                    donation.save()
                    
            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'method not allowed'}, status=405)


def juin_payment_status_check(request, external_id):
    """Vérifier le statut du paiement (AJAX polling)"""
    donation = get_object_or_404(JUINDonation, external_id=external_id)
    
    # Toujours re-vérifier depuis Freemopay si le paiement est en cours ou si on a une référence
    if donation.payment_status in ('initiated', 'processing') and donation.freemopay_reference:
        try:
            from .propenta_service import PropentaPaymentProcessor, PropentaWebhookHandler
            service = PropentaPaymentProcessor()
            check = service.check_payment_status(donation.freemopay_reference)
            if check.get('success'):
                raw_status = check.get('status', '').upper()
                raw_data = check.get('data') or {}
                reason = raw_data.get('reason', '')
                if raw_status in ('SUCCESS', 'COMPLETED', 'PAID', 'SUCCESSFUL'):
                    donation.is_confirmed = True
                    donation.payment_status = 'completed'
                    donation.save()
                elif raw_status in ('FAILED', 'FAILURE', 'ERROR', 'EXPIRED', 'CANCELLED'):
                    donation.payment_status = 'failed'
                    donation.save()
                    return JsonResponse({
                        'status': 'failed',
                        'is_confirmed': False,
                        'reason': reason or 'Paiement échoué. Vérifiez votre solde ou réessayez.'
                    })
        except Exception as e:
            logger.error(f"[PAYMENT_STATUS] Erreur vérification: {e}")
                
    return JsonResponse({
        'status': donation.payment_status,
        'is_confirmed': donation.is_confirmed
    })


def juin_sponsor_request(request):
    """Formulaire de demande de partenariat"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    if request.method == 'POST':
        form = JUINSponsorRequestForm(request.POST, request.FILES)
        if form.is_valid():
            sponsor = form.save(commit=False)
            sponsor.edition = edition
            sponsor.save()
            
            # Notify admin
            try:
                from django.core.mail import EmailMessage
                EmailMessage(
                    subject=f'[J.U.IN] Nouvelle demande de sponsor: {sponsor.company_name}',
                    body=f"Entreprise: {sponsor.company_name}\nContact: {sponsor.contact_name}\nEmail: {sponsor.contact_email}\nNiveau: {sponsor.get_tier_display()}\n\nContribution: {sponsor.contribution}",
                    to=[settings.ASSOCIATION_EMAIL],
                ).send(fail_silently=True)
            except:
                pass
                
            messages.success(request, "Votre demande de partenariat a été envoyée avec succès ! Notre équipe vous contactera prochainement.")
            return redirect('juin')
    else:
        form = JUINSponsorRequestForm()
    
    return render(request, 'main/juin_become_partner.html', {'form': form, 'edition': edition})


def juin_sponsors_list(request):
    """Page publique des sponsors validés"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    from .models import JUINSponsor
    sponsors = JUINSponsor.objects.none()
    
    if edition:
        sponsors = edition.sponsors.filter(statut='approved').order_by('order', 'tier')
    
    # Grouper par tier
    tiers = {
        'gold': sponsors.filter(tier='gold'),
        'silver': sponsors.filter(tier='silver'),
        'bronze': sponsors.filter(tier='bronze'),
        'partner': sponsors.filter(tier='partner'),
        'institution': sponsors.filter(tier='institution'),
        'media': sponsors.filter(tier='media'),
    }
    
    return render(request, 'main/juin_sponsors.html', {
        'edition': edition,
        'tiers': tiers,
        'has_sponsors': sponsors.exists()
    })


def juin_activities_all(request):
    """Page d'agenda complet avec filtrage par type"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    activity_type = request.GET.get('type')
    activities = JUINActivity.objects.filter(edition=edition).order_by('date_activity') if edition else []
    
    if activity_type:
        activities = activities.filter(activity_type=activity_type)
        
    context = {
        'edition': edition,
        'activities': activities,
        'current_type': activity_type,
        'types': JUINActivity.TYPE_CHOICES
    }
    return render(request, 'main/juin_activities.html', context)


def juin_competition_register(request, competition_slug):
    """Inscription d'une équipe à une compétition"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    competition = get_object_or_404(JUINCompetition, slug=competition_slug, edition=edition)
    
    if not competition.is_open:
        messages.warning(request, "Les inscriptions pour cette compétition sont fermées.")
        return redirect('juin')
        
    from .forms import JUINTeamRegistrationForm
    if request.method == 'POST':
        form = JUINTeamRegistrationForm(request.POST, request.FILES, competition=competition)
        if form.is_valid():
            team = form.save(commit=False)
            team.competition = competition
            team.save()
            messages.success(request, f"L'équipe {team.name} a été inscrite avec succès ! En attente de validation.")
            return redirect('juin')
    else:
        form = JUINTeamRegistrationForm(competition=competition)
        
    return render(request, 'main/juin_competition_register.html', {
        'form': form,
        'competition': competition,
        'edition': edition
    })


def juin_competitions_status(request):
    """Page affichant l'état des compétitions et les équipes engagées"""
    from django.db import models as db_models
    edition = JUINEdition.objects.filter(is_active=True).first()
    competitions = JUINCompetition.objects.filter(edition=edition).prefetch_related(
        db_models.Prefetch('teams', queryset=JUINTeam.objects.filter(statut='approved'))
    ) if edition else []
    
    context = {
        'edition': edition,
        'competitions': competitions,
    }
    return render(request, 'main/juin_competitions.html', context)


def juin_commission_detail(request, slug):
    """Page de détail d'une commission avec ses membres validés"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    commission = get_object_or_404(JUINCommission, slug=slug, edition=edition)
    
    # Membres validés groupés par rôle (Order: President, Vice-President, Rapporteur Adjoint, Rapporteur Principal, Membre)
    from django.db.models import Case, When, Value, IntegerField
    role_order = Case(
        When(commission_role='president', then=Value(1)),
        When(commission_role='vice_president', then=Value(2)),
        When(commission_role='rapporteur_adj', then=Value(3)),
        When(commission_role='rapporteur', then=Value(4)),
        When(commission_role='membre', then=Value(5)),
        default=Value(10),
        output_field=IntegerField(),
    )
    members = commission.applications.filter(statut='approved').order_by(role_order, 'nom_prenom')
    
    context = {
        'edition': edition,
        'commission': commission,
        'members': members,
    }
    return render(request, 'main/juin_commission_detail.html', context)


def juin_guide(request):
    """Page Guide & FAQ pour le J.U.IN 2026"""
    return render(request, 'main/juin_guide.html')



# =============================================================================
# NEW FEATURES: PROJECTS & COMMISSIONS
# =============================================================================
from .forms import ProjectSubmissionForm, ClubCommissionApplicationForm

def project_submit(request):
    """Soumission d'un projet par un visiteur"""
    if request.method == 'POST':
        form = ProjectSubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            submission = form.save()
            messages.success(request, "Votre projet a été soumis avec succès ! Nous vous contacterons bientôt.")
            return redirect('project_submit_success')
    else:
        form = ProjectSubmissionForm()
    
    return render(request, 'main/project_submit.html', {'form': form})

def project_submit_success(request):
    """Page de succès après soumission de projet"""
    return render(request, 'main/project_submit_success.html')

def club_commissions_list(request):
    """Liste des directions permanentes du Club"""
    commissions = ClubCommission.objects.all()
    return render(request, 'main/club_commissions_list.html', {'commissions': commissions})

def club_commission_detail(request, slug):
    """Détail d'une commission du COMSAS avec ses responsables et ses membres validés"""
    commission = get_object_or_404(ClubCommission, slug=slug)
    
    # Responsables clés
    supervisor = commission.get_supervisor
    director = commission.get_director
    deputy_director = commission.get_deputy_director
    rapporteur = commission.get_rapporteur
    
    # Membres simples validés
    members = commission.applications.filter(status='approved', role_applied='member').order_by('nom_prenom')
    
    # Total de l'équipe validée
    total_approved = commission.applications.filter(status='approved').count()

    return render(request, 'main/club_commission_detail.html', {
        'commission': commission,
        'supervisor': supervisor,
        'director': director,
        'deputy_director': deputy_director,
        'rapporteur': rapporteur,
        'members': members,
        'total_approved': total_approved,
    })

def club_commission_apply(request):
    """Formulaire de candidature à une commission"""
    initial_data = {}
    commission_id = request.GET.get('commission')
    if commission_id:
        initial_data['commission'] = commission_id

    if request.method == 'POST':
        form = ClubCommissionApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Votre candidature a été transmise avec succès.")
            return redirect('club_commission_apply_success')
    else:
        form = ClubCommissionApplicationForm(initial=initial_data)
        
    return render(request, 'main/club_commission_apply.html', {'form': form})

def club_commission_apply_success(request):
    """Page de succès après candidature"""
    return render(request, 'main/club_commission_apply_success.html')


def member_portfolio(request, slug):
    member = get_object_or_404(Member, portfolio_slug=slug, portfolio_enabled=True)
    
    member_projects = Project.objects.filter(title_fr__icontains=member.nom_prenom) | \
                      Project.objects.filter(description_fr__icontains=member.nom_prenom)

    from django.db.models import Q  # ← Import Q directement
    
    similar_members = Member.objects.filter(
        portfolio_enabled=True
    ).exclude(id=member.id).filter(
        Q(promotion=member.promotion) | Q(niveau=member.niveau)  # ← Q sans préfixe models.
    ).order_by('?')[:3]
    
    from .models import EventRegistration
    registrations = EventRegistration.objects.filter(email=member.email, is_confirmed=True).select_related('event')
    
    return render(request, 'main/member_portfolio.html', {
        'member': member,
        'member_projects': member_projects,
        'similar_members': similar_members,
        'registrations': registrations
    })

def delegate_detail(request, slug):
    """Page de détail d'un délégué"""
    delegate = get_object_or_404(Delegate, slug=slug)
    latest_news = BlogArticle.objects.filter(is_published=True).order_by('-published_at')[:3]
    return render(request, 'main/delegate_detail.html', {
        'delegate': delegate,
        'latest_news': latest_news
    })

# =============================================================================
# NEW MODULES: ACADEMIC RESOURCES & JOB BOARD
# =============================================================================

from .models import AcademicResource, JobOffer, NIVEAU_CHOICES, RESOURCE_TYPE_CHOICES, OFFER_TYPE_CHOICES
from .forms import AcademicResourceForm, JobOfferForm

def resources_list(request):
    """Page listant les ressources académiques"""
    resources = AcademicResource.objects.filter(is_approved=True).order_by('-created_at')
    
    # Filtres
    niveau = request.GET.get('niveau')
    resource_type = request.GET.get('type')
    
    if niveau:
        resources = resources.filter(niveau=niveau)
    if resource_type:
        resources = resources.filter(resource_type=resource_type)
        
    return render(request, 'main/resources_list.html', {
        'resources': resources,
        'niveaux': NIVEAU_CHOICES,
        'types': RESOURCE_TYPE_CHOICES,
    })

def resource_upload(request):
    """Soumettre une ressource"""
    if request.method == 'POST':
        form = AcademicResourceForm(request.POST, request.FILES)
        if form.is_valid():
            resource = form.save(commit=False)
            resource.is_approved = False  # Modération requise
            resource.save()
            messages.success(request, "Merci ! Votre ressource a été soumise et est en attente de modération.")
            return redirect('resources_list')
    else:
        form = AcademicResourceForm()
        
    return render(request, 'main/resource_upload.html', {'form': form})

def job_board(request):
    """Job Board Alumni"""
    offers = JobOffer.objects.filter(is_active=True, is_approved=True).order_by('-created_at')
    
    offer_type = request.GET.get('type')
    if offer_type:
        offers = offers.filter(offer_type=offer_type)
        
    return render(request, 'main/job_board.html', {
        'offers': offers,
        'types': OFFER_TYPE_CHOICES,
    })

def job_offer_create(request):
    """Publier une offre d'emploi ou de stage"""
    if request.method == 'POST':
        form = JobOfferForm(request.POST)
        if form.is_valid():
            offer = form.save(commit=False)
            offer.is_approved = False
            offer.save()
            messages.success(request, "Merci ! L'offre a été soumise avec succès.")
            return redirect('job_board')
    else:
        form = JobOfferForm()
        
    return render(request, 'main/job_offer_create.html', {'form': form})

def members_list(request):
    """Annuaire de tous les membres du COMSAS"""
    members = Member.objects.filter(is_active=True).order_by('nom_prenom')
    
    # Recherche
    q = request.GET.get('q', '')
    if q:
        members = members.filter(Q(nom_prenom__icontains=q) | Q(skills__icontains=q) | Q(technologies__icontains=q))
    
    paginator = Paginator(members, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'main/members_list.html', {
        'members': page_obj,
        'q': q
    })

def contest_candidate_register(request, contest_slug):
    """Inscription individuelle à un concours (Général)"""
    contest = get_object_or_404(Contest, slug=contest_slug, is_active=True)
    
    if not contest.allow_public_candidates:
        messages.error(request, "Les inscriptions publiques ne sont pas ouvertes pour ce concours.")
        if 'miss-mister' in contest.slug or 'juin' in contest.slug:
            return redirect('juin_miss_mister')
        return redirect('contest_detail', slug=contest.slug)

    if request.method == 'POST':
        from .forms import CandidateRegistrationForm
        form = CandidateRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            candidate = form.save(commit=False)
            candidate.contest = contest
            candidate.status = 'pending'
            candidate.save()
            messages.success(request, "Votre candidature a été soumise avec succès ! Elle sera visible après validation par l'administration.")
            if 'miss-mister' in contest.slug or 'juin' in contest.slug:
                return redirect('juin_miss_mister')
            return redirect('contest_detail', slug=contest.slug)
    else:
        from .forms import CandidateRegistrationForm
        form = CandidateRegistrationForm()
        
    template_name = 'main/juin_contest/register.html' if ('miss-mister' in contest.slug or 'miss-master' in contest.slug or 'juin' in contest.slug) else 'main/contests/candidate_register.html'
        
    return render(request, template_name, {'form': form, 'contest': contest})

from .models import JUINCandidate, JUINVote

def juin_miss_mister_register(request, contest_slug=None):
    """Vue dédiée à l'inscription Miss/Mister JUIN 2026"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    if not edition:
        messages.error(request, "Aucune édition active du J.U.IN pour le moment.")
        return redirect('juin')

    if not edition.contest_registration_open:
        messages.warning(request, "Les inscriptions pour Miss & Mister J.U.IN 2026 sont désormais closes.")
        return redirect('juin_miss_mister')

    if request.method == 'POST':
        from .forms import JUINCandidateRegistrationForm
        form = JUINCandidateRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            candidate = form.save(commit=False)
            candidate.edition = edition
            candidate.status = 'pending'
            candidate.save()
            messages.success(request, "Votre candidature a été soumise avec succès ! Elle sera visible après validation.")
            return redirect('juin_miss_mister')
    else:
        from .forms import JUINCandidateRegistrationForm
        form = JUINCandidateRegistrationForm()
        
    return render(request, 'main/juin_contest/register.html', {
        'form': form, 
        'edition': edition,
        'title': "Inscription Miss & Mister"
    })

def juin_candidates_status(request, contest_slug=None):
    """Affichage des candidats retenus pour un concours JUIN"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    candidates = JUINCandidate.objects.filter(edition=edition, status='approved').order_by('name') if edition else []
    
    return render(request, 'main/juin_candidates.html', {
        'edition': edition,
        'candidates': candidates
    })

from .propenta_service import PropentaPaymentProcessor, PropentaWebhookHandler

@csrf_exempt
def propenta_webhook(request):
    """
    Webhook officiel Propenta Pay V2 (configuré sur https://www.comsas-uy1.com/webhook)
    Reçoit les notifications d'état des transactions Mobile Money (Orange Money & MTN MoMo)
    """
    if request.method == 'POST':
        result = PropentaWebhookHandler.handle_webhook(request.body)
        if result.get('success'):
            return JsonResponse({'status': 'ok', 'result': result})
        return JsonResponse({'status': 'error', 'message': result.get('error')}, status=400)
    return HttpResponseForbidden()

# Alias de rétro-compatibilité
juin_freemopay_webhook = propenta_webhook

def contest_vote_initiate(request):
    """Initier un vote payant (100 FCFA/voix)"""
    if request.method == 'POST':
        candidate_id = request.POST.get('candidate_id')
        vote_count = int(request.POST.get('vote_count', 1))
        phone = request.POST.get('phone')
        
        if not candidate_id or not phone or vote_count < 1:
            return JsonResponse({'success': False, 'error': 'Données invalides'}, status=400)
            
        candidate = get_object_or_404(Candidate, id=candidate_id)
        amount = vote_count * 100
        transaction_id = f"VOTE-{uuid.uuid4().hex[:8].upper()}"
        
        voter_name = request.POST.get('voter_name')
        voter_school = request.POST.get('voter_school')
        operator = request.POST.get('operator')
        is_anonymous = request.POST.get('is_anonymous') == 'true'
        
        vote = Vote.objects.create(
            contest=candidate.contest,
            candidate=candidate,
            voter_phone=phone,
            operator=operator,
            voter_name=voter_name,
            voter_school=voter_school,
            is_anonymous=is_anonymous,
            vote_count=vote_count,
            amount=amount,
            transaction_id=transaction_id,
            status='pending',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT')
        )
        
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        result = processor.process_vote_payment(vote)
        
        if result.get('success'):
            return JsonResponse({
                'success': True,
                'transaction_id': transaction_id,
                'amount': amount,
                'message': result.get('message')
            })
        else:
            vote.status = 'failed'
            vote.save()
            return JsonResponse({'success': False, 'error': result.get('error')})
            
    return JsonResponse({'success': False, 'error': 'Méthode non autorisée'}, status=405)

def vote_status_check(request, transaction_id):
    """Vérifier le statut d'un vote (polling)"""
    vote = get_object_or_404(Vote, transaction_id=transaction_id)
    
    # Si toujours en cours, on peut tenter une vérification active si besoin
    if vote.status == 'processing':
        processor = PropentaPaymentProcessor()
        check = processor.verify_payment_status(vote)
        if check.get('success') and check.get('status') == 'completed':
            processor.confirm_payment(vote)
            
    return JsonResponse({
        'status': vote.status,
        'is_confirmed': vote.status == 'completed',
        'candidate_name': vote.candidate.name,
        'vote_count': vote.vote_count
    })

def vote_complete(request, transaction_id):
    """Page de confirmation finale du vote (Succès ou Échec)"""
    vote = get_object_or_404(Vote, transaction_id=transaction_id)
    return render(request, 'main/contests/vote_complete.html', {'vote': vote})


def juin_vote_initiate(request):
    """Initier un vote payant JUIN (100 FCFA/voix)"""
    if request.method == 'POST':
        candidate_id = request.POST.get('candidate_id')
        vote_count = int(request.POST.get('vote_count', 1))
        phone = request.POST.get('phone')
        
        if not candidate_id or not phone or vote_count < 1:
            return JsonResponse({'success': False, 'error': 'Données invalides'}, status=400)
            
        candidate = get_object_or_404(JUINCandidate, id=candidate_id)
        
        # Vérification si les votes sont ouverts
        if not candidate.edition.contest_voting_active:
            return JsonResponse({'success': False, 'error': 'Les votes sont actuellement clos pour ce concours.'}, status=403)
        amount = vote_count * 100
        import uuid
        transaction_id = f"JUINVOTE-{uuid.uuid4().hex[:8].upper()}"
        
        voter_name = request.POST.get('voter_name')
        voter_school = request.POST.get('voter_school')
        operator = request.POST.get('operator')
        is_anonymous = request.POST.get('is_anonymous') == 'true'
        
        vote = JUINVote.objects.create(
            edition=candidate.edition,
            candidate=candidate,
            voter_phone=phone,
            operator=operator,
            voter_name=voter_name,
            voter_school=voter_school,
            is_anonymous=is_anonymous,
            vote_count=vote_count,
            amount=amount,
            transaction_id=transaction_id,
            status='pending',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT')
        )
        
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        result = processor.process_vote_payment(vote)
        
        if result.get('success'):
            return JsonResponse({
                'success': True,
                'transaction_id': transaction_id,
                'amount': amount,
                'message': result.get('message')
            })
        else:
            vote.status = 'failed'
            vote.save()
            logger.error(f"[JUIN_VOTE] Paiement échoué pour {transaction_id}: {result.get('error')}")
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Erreur de paiement inconnue'),
                'transaction_id': transaction_id
            })
            
    return JsonResponse({'success': False, 'error': 'Méthode non autorisée'}, status=405)

def juin_vote_status_check(request, transaction_id):
    """Vérifier le statut d'un vote JUIN (polling)"""
    vote = get_object_or_404(JUINVote, transaction_id=transaction_id)
    
    if vote.status == 'processing':
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        check = processor.verify_payment_status(vote)
        if check.get('success') and check.get('status') == 'completed':
            processor.confirm_payment(vote)
            
    return JsonResponse({
        'status': vote.status,
        'is_confirmed': vote.status == 'completed',
        'candidate_name': vote.candidate.name,
        'vote_count': vote.vote_count
    })

def juin_vote_complete(request, transaction_id):
    """Page de confirmation finale du vote JUIN"""
    vote = get_object_or_404(JUINVote, transaction_id=transaction_id)
    return render(request, 'main/contests/vote_complete.html', {'vote': vote})

# ============= MISS & MISTER J.U.IN 2026 =============

def juin_miss_mister_contest(request):
    """Page principale du concours Miss & Mister J.U.IN 2026"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    if not edition:
        edition = JUINEdition.objects.order_by('-edition_number').first()
    
    if not edition:
        candidates = []
        misses = []
        misters = []
    else:
        candidates = JUINCandidate.objects.filter(edition=edition, status='approved').order_by('candidate_type', 'name')
        misses = [c for c in candidates if c.candidate_type == 'miss']
        misters = [c for c in candidates if c.candidate_type == 'mister']
    
    from .models import SCHOOL_CHOICES
    context = {
        'edition': edition,
        'misses': misses,
        'misters': misters,
        'candidates': candidates,
        'school_choices': SCHOOL_CHOICES,
        'total_votes': sum(c.votes_count for c in candidates) if candidates else 0
    }
    return render(request, 'main/juin_contest/list.html', context)

def juin_candidate_detail(request, pk):
    """Page de détail d'un candidat Miss/Mister"""
    candidate = get_object_or_404(JUINCandidate, pk=pk)
    edition = candidate.edition
    
    # Stats simples
    all_candidates = JUINCandidate.objects.filter(edition=edition, status='approved')
    total_votes_contest = sum(c.votes_count for c in all_candidates)
    rank = all_candidates.filter(votes_count__gt=candidate.votes_count).count() + 1
    
    # Traitement vidéo YouTube
    embed_video_url = None
    if candidate.video_url:
        if 'youtube.com/watch?v=' in candidate.video_url:
            embed_video_url = candidate.video_url.replace('watch?v=', 'embed/')
        elif 'youtu.be/' in candidate.video_url:
            embed_video_url = candidate.video_url.replace('youtu.be/', 'youtube.com/embed/')

    context = {
        'candidate': candidate,
        'edition': edition,
        'rank': rank,
        'total_votes_contest': total_votes_contest,
        'percentage': round((candidate.votes_count / total_votes_contest * 100), 1) if total_votes_contest > 0 else 0,
        'embed_video_url': embed_video_url
    }
    return render(request, 'main/juin_contest/detail.html', context)

def juin_contest_results(request):
    """Page des résultats en temps réel avec graphiques"""
    edition = JUINEdition.objects.filter(is_active=True).first()
    if not edition:
        return redirect('index')
        
    if not edition.contest_results_published:
        return render(request, 'main/juin_contest/results_soon.html', {'edition': edition})
        
    candidates = JUINCandidate.objects.filter(edition=edition, status='approved').order_by('-votes_count')
    total_votes = sum(c.votes_count for c in candidates)
    
    # Rankings per type
    misses = candidates.filter(candidate_type='miss')
    misters = candidates.filter(candidate_type='mister')
    
    # Data for charts
    labels = [c.name for c in candidates[:10]] # Top 10 for chart
    votes_data = [c.votes_count for c in candidates[:10]]
    
    # Results per school
    school_results = {}
    for c in candidates:
        school = c.get_school_display() or "Autre"
        school_results[school] = school_results.get(school, 0) + c.votes_count
    
    school_labels = list(school_results.keys())
    school_data = list(school_results.values())
    
    import json
    context = {
        'edition': edition,
        'candidates': candidates,
        'misses': misses,
        'misters': misters,
        'total_votes': total_votes,
        'chart_labels': json.dumps(labels),
        'chart_data': json.dumps(votes_data),
        'school_labels': json.dumps(school_labels),
        'school_data': json.dumps(school_data),
    }
    return render(request, 'main/juin_contest/results.html', context)


# =============================================================================
# API RECHERCHE DOCUMENTS & CHATBOT MULTI-CANAL
# =============================================================================

def api_document_search(request):
    """API de recherche instantanée pour modèles de requêtes et archives"""
    query = request.GET.get('q', '').strip()
    results = []

    if query:
        docs = RequestDocument.objects.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        ).order_by('-downloads_count')[:10]
        
        for d in docs:
            results.append({
                'id': d.id,
                'title': d.title,
                'description': d.description or '',
                'doc_type': d.doc_type,
                'category': 'Modèle de Requête',
                'downloads_count': d.downloads_count,
                'download_url': reverse('download_document', kwargs={'pk': d.id}),
                'preview_url': d.file.url if d.file else '',
                'is_pdf': d.doc_type == 'pdf' or (bool(d.file) and d.file.name.lower().endswith('.pdf')),
            })
            
        archives = Archive.objects.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        ).order_by('-downloads_count')[:5]
        
        for a in archives:
            results.append({
                'id': a.id,
                'title': a.title,
                'description': a.description or f"Archive {a.academic_year} · {a.level}",
                'doc_type': 'pdf' if (a.file and a.file.name.lower().endswith('.pdf')) else 'archive',
                'category': f"Archive ({a.get_category_display()})",
                'downloads_count': a.downloads_count,
                'download_url': reverse('archive_download', kwargs={'slug': a.slug}) if a.slug else (a.file.url if a.file else '#'),
                'preview_url': a.file.url if a.file else '',
                'is_pdf': bool(a.file) and a.file.name.lower().endswith('.pdf'),
            })
    else:
        docs = RequestDocument.objects.all().order_by('-downloads_count', '-created_at')[:6]
        for d in docs:
            results.append({
                'id': d.id,
                'title': d.title,
                'description': d.description or '',
                'doc_type': d.doc_type,
                'category': 'Modèle de Requête',
                'downloads_count': d.downloads_count,
                'download_url': reverse('download_document', kwargs={'pk': d.id}),
                'preview_url': d.file.url if d.file else '',
                'is_pdf': d.doc_type == 'pdf' or (bool(d.file) and d.file.name.lower().endswith('.pdf')),
            })

    return JsonResponse({'status': 'success', 'count': len(results), 'results': results})


@csrf_exempt
def api_chatbot_message(request):
    """Enregistre un message reçu depuis le widget Chatbot du site"""
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)
    
    try:
        data = json.loads(request.body) if request.body else request.POST
        name = data.get('nom_prenom', '').strip() or 'Étudiant Visiteur'
        email = data.get('email', '').strip() or 'chatbot@comsas-uy1.com'
        phone = data.get('telephone', '').strip()
        user_message = data.get('message', '').strip()
        topic = data.get('topic', '').strip()

        if not user_message:
            return JsonResponse({'status': 'error', 'message': 'Le message ne peut pas être vide.'}, status=400)

        subject = f"[Chatbot] {topic or user_message[:40]}"

        contact_obj = Contact.objects.create(
            nom_prenom=name,
            email=email,
            telephone=phone,
            sujet=subject,
            message=user_message,
            is_read=False,
            is_replied=False,
        )

        return JsonResponse({
            'status': 'success',
            'message_id': contact_obj.id,
            'reply': "Votre message a été transmis à l'équipe du COMS.A.S. Un administrateur vous répondra dans les plus brefs délais."
        })
    except Exception as e:
        logger.error(f"Erreur API Chatbot: {e}")
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)


# =============================================================================
# COFESTI (FESTI-NOËL COMSAS) VIEWS
# =============================================================================
from .models import (
    CofestiEdition, CofestiCandidate, CofestiVote, CofestiSportTournament,
    CofestiTeam, CofestiPicnic, CofestiPicnicBooking,
    CofestiSponsorshipRegistration, CofestiOrganizingMember
)

def _get_cofesti_edition(year=None):
    if year:
        edition = CofestiEdition.objects.filter(year=year).first()
        if edition:
            return edition
    edition = CofestiEdition.get_current()
    if not edition:
        import datetime
        edition, _ = CofestiEdition.objects.get_or_create(
            year=2026,
            defaults={
                'title': "COFESTI 2026, Festi-Noël du COM.S.AS",
                'theme': "Célébration, Excellence & Solidarité Estudiantine",
                'description': "Le grand festival festif et sportif de fin d'année du Département d'Informatique de l'Université de Yaoundé I.",
                'start_date': datetime.date(2026, 12, 1),
                'end_date': datetime.date(2026, 12, 23),
                'location': "Université de Yaoundé I",
                'is_active': True,
                'miss_master_active': True,
                'miss_master_voting_open': True,
                'sports_active': True,
                'picnics_active': True,
                'sponsorship_gala_active': True,
                'vote_unit_price': 100,
            }
        )
    return edition

def cofesti_home(request, year=None):
    """Page d'accueil du Hub COFESTI (Programme officiel complet 30 nov., 19 déc. 2026)"""
    from .cofesti_programme_data import (
        COFESTI_PROGRAMME_ACTIVITIES,
        COFESTI_JOURNEY_STEPS,
        COFESTI_DOMAINES_RAPPROCHEMENT,
        COFESTI_PAYMENT_ANTIPHISHING,
        COFESTI_DATES_LABEL,
        COFESTI_HERO_KICKER,
    )
    edition = _get_cofesti_edition(year)
    all_editions = CofestiEdition.objects.order_by('-year')
    
    candidates_miss = edition.candidates.filter(contest_type='miss', is_approved=True).order_by('-votes_count')[:4]
    candidates_master = edition.candidates.filter(contest_type='master', is_approved=True).order_by('-votes_count')[:4]
    candidates_voice = edition.candidates.filter(contest_type='voice', is_approved=True).order_by('-votes_count')[:4]
    
    tournaments = edition.tournaments.all()[:6]
    picnics = edition.picnics.filter(is_active=True).order_by('order')
    bureau_members = edition.committee_members.filter(bloc='bloc1').order_by('order')
    commission_members = edition.committee_members.filter(bloc='bloc2').order_by('order')
    
    # Statistiques
    total_votes = sum(c.votes_count for c in edition.candidates.all())
    total_candidates = edition.candidates.filter(is_approved=True).count()
    total_teams = CofestiTeam.objects.filter(tournament__edition=edition).count()
    total_picnic_goers = CofestiPicnicBooking.objects.filter(picnic__edition=edition).count()
    
    context = {
        'edition': edition,
        'all_editions': all_editions,
        'candidates_miss': candidates_miss,
        'candidates_master': candidates_master,
        'candidates_voice': candidates_voice,
        'tournaments': tournaments,
        'picnics': picnics,
        'bureau_members': bureau_members,
        'commission_members': commission_members,
        'total_votes': total_votes,
        'total_candidates': total_candidates,
        'total_teams': total_teams,
        'total_picnic_goers': total_picnic_goers,
        'programme_activities': COFESTI_PROGRAMME_ACTIVITIES,
        'journey_steps': COFESTI_JOURNEY_STEPS,
        'domaines_rapprochement': COFESTI_DOMAINES_RAPPROCHEMENT,
        'payment_antiphishing': COFESTI_PAYMENT_ANTIPHISHING,
        'cofesti_dates_label': COFESTI_DATES_LABEL,
        'cofesti_hero_kicker': COFESTI_HERO_KICKER,
    }
    otaku_picnic = edition.picnics.filter(theme__icontains='otaku').first() if edition else None
    context['otaku_picnic'] = otaku_picnic
    return render(request, 'main/cofesti/home.html', context)

def cofesti_miss_master(request, year=None):
    """Page Concours Miss & Master et Finale The Voice du COFESTI avec statistiques en temps réel et graphiques."""
    import json
    edition = _get_cofesti_edition(year)
    
    # Séparation stricte : Miss d'un côté, Master de l'autre
    candidates_miss = list(edition.candidates.filter(contest_type='miss', is_approved=True).prefetch_related('photos').order_by('-votes_count', 'number'))
    candidates_master = list(edition.candidates.filter(contest_type='master', is_approved=True).prefetch_related('photos').order_by('-votes_count', 'number'))
    candidates_voice = list(edition.candidates.filter(contest_type='voice', is_approved=True).prefetch_related('photos').order_by('-votes_count', 'number'))
    
    # Statistiques Miss en direct
    total_votes_miss = sum(c.votes_count for c in candidates_miss)
    leader_miss = candidates_miss[0] if candidates_miss and candidates_miss[0].votes_count > 0 else None
    leader_miss_gap = 0
    if leader_miss and len(candidates_miss) > 1:
        leader_miss_gap = leader_miss.votes_count - candidates_miss[1].votes_count
    elif leader_miss:
        leader_miss_gap = leader_miss.votes_count

    for rank, c in enumerate(candidates_miss, start=1):
        c.rank = rank
        c.percentage = round((c.votes_count / total_votes_miss * 100), 1) if total_votes_miss > 0 else 0
        c.gap_with_leader = (leader_miss.votes_count - c.votes_count) if (leader_miss and c != leader_miss) else 0

    # Statistiques Master en direct
    total_votes_master = sum(c.votes_count for c in candidates_master)
    leader_master = candidates_master[0] if candidates_master and candidates_master[0].votes_count > 0 else None
    leader_master_gap = 0
    if leader_master and len(candidates_master) > 1:
        leader_master_gap = leader_master.votes_count - candidates_master[1].votes_count
    elif leader_master:
        leader_master_gap = leader_master.votes_count

    for rank, c in enumerate(candidates_master, start=1):
        c.rank = rank
        c.percentage = round((c.votes_count / total_votes_master * 100), 1) if total_votes_master > 0 else 0
        c.gap_with_leader = (leader_master.votes_count - c.votes_count) if (leader_master and c != leader_master) else 0

    # Données pour les graphiques Chart.js
    chart_miss_data = {
        'labels': [c.name for c in candidates_miss],
        'data': [c.votes_count for c in candidates_miss],
        'colors': ['#E91E63', '#ec407a', '#f06292', '#f48fb1', '#f8bbd0', '#ad1457', '#880e4f'][:len(candidates_miss)]
    }
    chart_master_data = {
        'labels': [c.name for c in candidates_master],
        'data': [c.votes_count for c in candidates_master],
        'colors': ['#C2185B', '#D81B60', '#E91E63', '#ec407a', '#ad1457', '#880e4f'][:len(candidates_master)]
    }

    current_tab = request.GET.get('tab', 'miss')
    if current_tab not in ['miss', 'master', 'voice', 'stats']:
        current_tab = 'miss'

    mm_registered = edition.candidates.count() if edition else 0
    mm_max = edition.miss_master_max_places if edition else 30
    mm_remaining = max(0, mm_max - mm_registered)
    mm_percent = min(100, int(round((mm_registered / mm_max) * 100))) if mm_max else 0

    context = {
        'edition': edition,
        'current_tab': current_tab,
        'candidates_miss': candidates_miss,
        'candidates_master': candidates_master,
        'candidates_voice': candidates_voice,
        'miss_count': len(candidates_miss),
        'master_count': len(candidates_master),
        'voice_count': len(candidates_voice),
        'mm_registered': mm_registered,
        'mm_max': mm_max,
        'mm_remaining': mm_remaining,
        'mm_percent': mm_percent,
        'total_votes_miss': total_votes_miss,
        'total_votes_master': total_votes_master,
        'leader_miss': leader_miss,
        'leader_miss_gap': leader_miss_gap,
        'leader_master': leader_master,
        'leader_master_gap': leader_master_gap,
        'chart_miss_json': json.dumps(chart_miss_data),
        'chart_master_json': json.dumps(chart_master_data),
    }
    return render(request, 'main/cofesti/miss_master.html', context)


def cofesti_candidate_apply(request, year=None):
    """Formulaire de candidature Miss ou Master (avec 1 à 5 photos, bio et message de campagne)"""
    edition = _get_cofesti_edition(year)
    if not edition:
        messages.error(request, _("Édition COFESTI introuvable."))
        return redirect('cofesti_home')
    if not edition.miss_master_active:
        messages.warning(request, _("Les inscriptions au concours Miss & Master sont actuellement clôturées par le comité."))
        return redirect('cofesti_miss_master')

    from .forms import CofestiCandidateApplicationForm
    from .models import CofestiCandidatePhoto

    if request.method == 'POST':
        form = CofestiCandidateApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            candidate = form.save(commit=False)
            candidate.edition = edition
            candidate.status = 'pending'
            candidate.is_approved = False  # En attente de validation admin
            candidate.application_fee = Decimal('2000.00')
            candidate.pay_later = bool(form.cleaned_data.get('pay_later', False))
            candidate.is_paid = False
            candidate.transaction_id = f"COFESTI-CAND-{uuid.uuid4().hex[:10].upper()}"

            # Numéro automatique dans son concours
            num = CofestiCandidate.objects.filter(edition=edition, contest_type=candidate.contest_type).count() + 1
            candidate.number = num
            candidate.save()

            # Sauvegarde des photos additionnelles (jusqu'à 4 additionnelles = 5 photos au total avec la principale)
            files = request.FILES.getlist('additional_photos')
            saved_count = 1
            for idx, img_file in enumerate(files[:4]):
                try:
                    if img_file.size <= 5 * 1024 * 1024:
                        CofestiCandidatePhoto.objects.create(
                            candidate=candidate,
                            image=img_file,
                            order=idx + 1,
                            caption=f"Photo #{idx + 2} de {candidate.name}"
                        )
                        saved_count += 1
                except Exception:
                    pass

            contest_label = "Miss Département" if candidate.contest_type == 'miss' else "Master Département"
            if candidate.pay_later:
                messages.success(
                    request,
                    _(f"Félicitations {candidate.name} ! Votre candidature pour {contest_label} a été enregistrée ({saved_count} photo(s)) avec l'option « Payer plus tard ». Non payé : veuillez contacter le comité d'organisation afin de régler vos frais de candidature (2 000 FCFA) avant le 5 décembre à 23 h 59.")
                )
            else:
                from .propenta_service import PropentaPaymentProcessor
                processor = PropentaPaymentProcessor()
                res = processor.initiate_payment(
                    amount=2000,
                    phone_number=candidate.phone,
                    description=f"Candidature {contest_label} - {candidate.name}",
                    external_id=candidate.transaction_id,
                )
                if res.get('success'):
                    messages.success(
                        request,
                        _(f"Félicitations {candidate.name} ! Votre candidature ({saved_count} photo(s)) est enregistrée. Une demande Mobile Money de 2 000 FCFA a été envoyée sur {candidate.phone}. Validez avec votre code secret.")
                    )
                else:
                    messages.warning(
                        request,
                        _(f"Votre candidature pour {contest_label} ({saved_count} photo(s)) est enregistrée (Réf : {candidate.transaction_id}), mais le paiement automatique de 2 000 FCFA n'a pas abouti. Veuillez contacter le comité pour régler avant le 5 décembre à 23 h 59.")
                    )
            return redirect('cofesti_miss_master')
        else:
            messages.error(request, _("Veuillez corriger les erreurs indiquées dans le formulaire (photo principale obligatoire, format valide)."))
    else:
        init_type = request.GET.get('type', 'miss')
        if init_type not in ['miss', 'master']:
            init_type = 'miss'
        form = CofestiCandidateApplicationForm(initial={'contest_type': init_type})

    context = {
        'edition': edition,
        'form': form,
    }
    return render(request, 'main/cofesti/candidate_apply.html', context)

def cofesti_sports(request, year=None):
    """Page Compétitions Sportives & Jeux de Salle du COFESTI"""
    from .cofesti_programme_data import (
        COFESTI_ACTIVITIES_BY_SLUG,
        COFESTI_CONSOLES_POSTES,
        COFESTI_GAMING_3DAYS,
    )
    edition = _get_cofesti_edition(year)
    tournaments = edition.tournaments.all().order_by('order')
    
    terrain_tournaments = tournaments.filter(category__in=['football_m', 'football_f', 'basketball_m', 'basketball_f', 'handball', 'volleyball', 'tennis'])
    gaming_tournaments = tournaments.filter(category__in=['gaming_fifa', 'gaming_storm', 'gaming_cod'])
    strategy_tournaments = tournaments.filter(category__in=['strategy_chess', 'strategy_ludo', 'virtual_other'])
    
    context = {
        'edition': edition,
        'tournaments': tournaments,
        'terrain_tournaments': terrain_tournaments,
        'gaming_tournaments': gaming_tournaments,
        'strategy_tournaments': strategy_tournaments,
        'football_data': COFESTI_ACTIVITIES_BY_SLUG.get('football'),
        'jeux_data': COFESTI_ACTIVITIES_BY_SLUG.get('jeux'),
        'consoles_postes': COFESTI_CONSOLES_POSTES,
        'gaming_3days': COFESTI_GAMING_3DAYS,
    }
    return render(request, 'main/cofesti/sports.html', context)

def cofesti_picnics(request, year=None):
    """Page Pique-Niques & Séances Cinéma de Décembre"""
    from .cofesti_programme_data import COFESTI_PROGRAMME_ACTIVITIES
    edition = _get_cofesti_edition(year)
    picnics = edition.picnics.filter(is_active=True).order_by('order', 'picnic_date')
    otaku_picnic = edition.picnics.filter(theme__icontains='otaku').first() if edition else None
    sorties_programme = [a for a in COFESTI_PROGRAMME_ACTIVITIES if a.get('famille') == 'SORTIES']
    
    context = {
        'edition': edition,
        'picnics': picnics,
        'otaku_picnic': otaku_picnic,
        'sorties_programme': sorties_programme,
    }
    return render(request, 'main/cofesti/picnics.html', context)

def cofesti_sponsorship(request, year=None):
    """Page Soirée de Parrainage & Gala (Restaurant N°2)"""
    from .cofesti_programme_data import COFESTI_ACTIVITIES_BY_SLUG, COFESTI_DOMAINES_RAPPROCHEMENT, COFESTI_PAYMENT_ANTIPHISHING
    edition = _get_cofesti_edition(year)
    sp_max = edition.sponsorship_max_places if edition else 350
    sp_mentors = Mentor.objects.filter(role='parrain').count()
    sp_coparrains = Mentor.objects.filter(role='co_parrain').count()
    sp_mentees = Mentee.objects.count()
    sp_total = sp_mentors + sp_coparrains + sp_mentees
    sp_remaining = max(0, sp_max - sp_total)
    sp_percent = min(100, int(round((sp_total / sp_max) * 100))) if sp_max else 0

    context = {
        'edition': edition,
        'parrainage_data': COFESTI_ACTIVITIES_BY_SLUG.get('parrainage'),
        'domaines_rapprochement': COFESTI_DOMAINES_RAPPROCHEMENT,
        'payment_antiphishing': COFESTI_PAYMENT_ANTIPHISHING,
        'sp_max': sp_max,
        'sp_total': sp_total,
        'sp_mentors': sp_mentors,
        'sp_coparrains': sp_coparrains,
        'sp_mentees': sp_mentees,
        'sp_remaining': sp_remaining,
        'sp_percent': sp_percent,
    }
    return render(request, 'main/cofesti/sponsorship.html', context)

def cofesti_programme(request, year=None):
    """Page Programme Officiel complet du COFESTI 2026 (12 activités + calendrier chronologique + grille tarifs + commissions)"""
    from .cofesti_programme_data import (
        COFESTI_PROGRAMME_ACTIVITIES,
        COFESTI_JOURNEY_STEPS,
        COFESTI_PAYMENT_ANTIPHISHING,
        COFESTI_CHRONO_CALENDAR,
        COFESTI_TARIFS_GRID,
        COFESTI_COMMISSIONS_ROLES,
    )
    edition = _get_cofesti_edition(year)
    famille = request.GET.get('famille', 'ALL').upper()
    if famille in ('JEUX', 'SOIREE', 'SORTIES'):
        filtered_activities = [a for a in COFESTI_PROGRAMME_ACTIVITIES if a['famille'] == famille]
    else:
        famille = 'ALL'
        filtered_activities = COFESTI_PROGRAMME_ACTIVITIES

    context = {
        'edition': edition,
        'activities': filtered_activities,
        'all_activities_count': len(COFESTI_PROGRAMME_ACTIVITIES),
        'current_famille': famille,
        'journey_steps': COFESTI_JOURNEY_STEPS,
        'payment_antiphishing': COFESTI_PAYMENT_ANTIPHISHING,
        'chrono_calendar': COFESTI_CHRONO_CALENDAR,
        'tarifs_grid': COFESTI_TARIFS_GRID,
        'commissions_roles': COFESTI_COMMISSIONS_ROLES,
    }
    return render(request, 'main/cofesti/programme.html', context)

def cofesti_activity_detail(request, slug, year=None):
    """Page de présentation complète d'une activité COFESTI (planning minuté, règles, tarifs, affiche)"""
    from .cofesti_programme_data import (
        COFESTI_ACTIVITIES_BY_SLUG,
        COFESTI_PROGRAMME_ACTIVITIES,
        COFESTI_DOMAINES_RAPPROCHEMENT,
        COFESTI_PAYMENT_ANTIPHISHING,
    )
    edition = _get_cofesti_edition(year)
    activity = COFESTI_ACTIVITIES_BY_SLUG.get(slug)
    if not activity:
        messages.info(request, _("Cette activité n'existe pas ou a été déplacée. Voici le programme officiel."))
        return redirect('cofesti_programme')

    other_activities = [a for a in COFESTI_PROGRAMME_ACTIVITIES if a['slug'] != slug][:4]

    context = {
        'edition': edition,
        'activity': activity,
        'other_activities': other_activities,
        'domaines_rapprochement': COFESTI_DOMAINES_RAPPROCHEMENT,
        'payment_antiphishing': COFESTI_PAYMENT_ANTIPHISHING,
    }
    return render(request, 'main/cofesti/activity_detail.html', context)

def cofesti_appel_projets(request, year=None):
    """Page dédiée et dépôt de dossier pour l'Appel à Projets Technologiques COFESTI 2026"""
    from .cofesti_programme_data import COFESTI_ACTIVITIES_BY_SLUG, COFESTI_DOMAINES_RAPPROCHEMENT
    edition = _get_cofesti_edition(year)
    activity_data = COFESTI_ACTIVITIES_BY_SLUG.get('appel-a-projets')
    db_activity = EventActivity.objects.filter(slug='cofesti-appel-a-projets').first()

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        level = request.POST.get('level', '').strip()
        domain = request.POST.get('domain', '').strip()
        project_title = request.POST.get('project_title', '').strip()
        project_desc = request.POST.get('project_desc', '').strip()
        team_members = request.POST.get('team_members', '').strip()

        if not full_name or not email or not phone or not project_title or not project_desc:
            messages.error(request, _("Veuillez remplir tous les champs obligatoires (nom, email, téléphone, titre et description du projet)."))
        elif db_activity:
            notes_full = f"Domaine : {domain}\nTitre du projet : {project_title}\n\nDescription :\n{project_desc}"
            if team_members:
                notes_full += f"\n\nMembres / Coéquipiers :\n{team_members}"
            app = EventActivityApplication.objects.create(
                activity=db_activity,
                full_name=full_name,
                email=email,
                phone=phone,
                level=level,
                team_name=project_title,
                team_members=team_members,
                notes=notes_full,
                amount=Decimal('0.00'),
                transaction_id=f"COFESTI-PROJ-{uuid.uuid4().hex[:10].upper()}",
                is_paid=True,
                status='confirmed',
            )
            messages.success(
                request,
                _("Félicitations %(name)s ! Votre projet « %(title)s » a été déposé avec succès auprès du comité COFESTI 2026.") % {
                    'name': full_name,
                    'title': project_title,
                }
            )
            return redirect('activity_application_status', uuid=app.uuid)
        else:
            messages.success(request, _("Votre projet a bien été transmis au comité COFESTI 2026."))
            return redirect('cofesti_programme')

    context = {
        'edition': edition,
        'activity': activity_data,
        'domaines': COFESTI_DOMAINES_RAPPROCHEMENT,
    }
    return render(request, 'main/cofesti/appel_projets.html', context)


def cofesti_mon_pass(request, year=None):
    """Espace 'Mon Pass & Mes Inscriptions COFESTI', Retrouver son pass QR code, ses sorties, tournois, projets et binôme."""
    from .cofesti_programme_data import COFESTI_PAYMENT_ANTIPHISHING
    edition = _get_cofesti_edition(year)

    query = (request.GET.get('q') or request.POST.get('q') or '').strip()
    searched = bool(query)

    mentors = []
    mentees = []
    picnic_bookings = []
    teams = []
    activity_apps = []
    candidates = []
    total_found = 0

    if searched:
        # Respect sécurité Cahier des Charges (section 10.3) : recherche par email complet ou UUID/code exact (pas par téléphone seul)
        is_email = '@' in query and '.' in query
        if is_email:
            mentors = list(Mentor.objects.filter(email__iexact=query).order_by('-created_at'))
            mentees = list(Mentee.objects.filter(email__iexact=query).order_by('-created_at'))
            picnic_bookings = list(CofestiPicnicBooking.objects.filter(email__iexact=query).select_related('picnic').order_by('-created_at'))
            activity_apps = list(EventActivityApplication.objects.filter(email__iexact=query).select_related('activity').order_by('-created_at'))
            candidates = list(CofestiCandidate.objects.filter(email__iexact=query).order_by('-created_at'))
        else:
            # Recherche par UUID exact, transaction_id exact ou ticket_code exact
            try:
                parsed_uuid = uuid.UUID(query)
                mentors = list(Mentor.objects.filter(uuid=parsed_uuid))
                mentees = list(Mentee.objects.filter(uuid=parsed_uuid))
                activity_apps = list(EventActivityApplication.objects.filter(uuid=parsed_uuid).select_related('activity'))
            except Exception:
                mentors = list(Mentor.objects.filter(transaction_id__iexact=query))
                mentees = list(Mentee.objects.filter(transaction_id__iexact=query))
                picnic_bookings = list(CofestiPicnicBooking.objects.filter(ticket_code__iexact=query).select_related('picnic'))
                activity_apps = list(EventActivityApplication.objects.filter(transaction_id__iexact=query).select_related('activity'))

        total_found = len(mentors) + len(mentees) + len(picnic_bookings) + len(teams) + len(activity_apps) + len(candidates)

    context = {
        'edition': edition,
        'query': query,
        'searched': searched,
        'mentors': mentors,
        'mentees': mentees,
        'picnic_bookings': picnic_bookings,
        'teams': teams,
        'activity_apps': activity_apps,
        'candidates': candidates,
        'total_found': total_found,
        'payment_antiphishing': COFESTI_PAYMENT_ANTIPHISHING,
    }
    return render(request, 'main/cofesti/mon_pass.html', context)


def cofesti_castings(request, year=None):
    """Page Castings Artistiques (30 nov, 17 déc, 16h–18h) & Candidature Meilleur Délégué (L1 à M2)."""
    from .cofesti_programme_data import COFESTI_MEILLEUR_DELEGUE_STEPS
    edition = _get_cofesti_edition(year)

    if request.method == 'POST':
        form_kind = request.POST.get('form_kind', 'casting')
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        level = request.POST.get('level', '').strip()

        if not full_name or not email or not phone:
            messages.error(request, _("Veuillez renseigner vos nom complet, e-mail et numéro WhatsApp."))
        elif form_kind == 'delegue':
            classe = request.POST.get('classe', '').strip()
            fonction = request.POST.get('fonction', '').strip()
            motivation = request.POST.get('motivation', '').strip()
            db_act = EventActivity.objects.filter(slug='cofesti-meilleur-delegue').first()
            if db_act:
                app = EventActivityApplication.objects.create(
                    activity=db_act,
                    full_name=full_name,
                    email=email,
                    phone=phone,
                    level=level or classe,
                    notes=f"Classe représentée : {classe}\nFonction : {fonction}\n\nMotivation :\n{motivation}",
                    amount=Decimal('0.00'),
                    transaction_id=f"COFESTI-DEL-{uuid.uuid4().hex[:10].upper()}",
                    is_paid=True,
                    status='confirmed',
                )
                messages.success(request, _("Félicitations %(name)s ! Votre candidature à l'élection du Meilleur Délégué a bien été enregistrée.") % {'name': full_name})
                return redirect('activity_application_status', uuid=app.uuid)
        else:
            stage_name = request.POST.get('stage_name', '').strip()
            discipline = request.POST.get('discipline', '').strip()
            format_type = request.POST.get('format_type', 'Solo').strip()
            group_members = request.POST.get('group_members', '').strip()
            description = request.POST.get('description', '').strip()
            materiel = request.POST.get('materiel', '').strip()
            dispo = request.POST.get('dispo', '').strip()
            db_act = EventActivity.objects.filter(slug='cofesti-castings-artistiques').first()
            if db_act:
                notes_txt = (
                    f"Discipline : {discipline} ({format_type})\n"
                    f"Nom de scène : {stage_name or full_name}\n"
                    f"Description de la prestation :\n{description}\n\n"
                    f"Besoins matériels : {materiel or 'Aucun précisé'}\n"
                    f"Disponibilités casting (16h-18h) : {dispo or 'À confirmer'}"
                )
                app = EventActivityApplication.objects.create(
                    activity=db_act,
                    full_name=full_name,
                    email=email,
                    phone=phone,
                    level=level,
                    team_name=stage_name or full_name,
                    team_members=group_members,
                    notes=notes_txt,
                    amount=Decimal('0.00'),
                    transaction_id=f"COFESTI-CAST-{uuid.uuid4().hex[:10].upper()}",
                    is_paid=True,
                    status='confirmed',
                )
                messages.success(request, _("Bravo %(name)s ! Votre inscription au casting artistique (%(disc)s) est enregistrée. Rendez-vous aux auditions de 16h à 18h !") % {'name': stage_name or full_name, 'disc': discipline})
                return redirect('activity_application_status', uuid=app.uuid)

    context = {
        'edition': edition,
        'delegue_steps': COFESTI_MEILLEUR_DELEGUE_STEPS,
    }
    return render(request, 'main/cofesti/castings.html', context)


from django.contrib.admin.views.decorators import staff_member_required


@staff_member_required
def cofesti_admin_dashboard(request):
    """Tableau de bord financier global & par activité COFESTI, gestion des ouvertures et retraits verrouillés Propenta Pay."""
    import json
    from .models import CofestiPayout
    from .propenta_service import PropentaPayAPIClient, LOCKED_TREASURY_ACCOUNTS

    edition = _get_cofesti_edition()
    api = PropentaPayAPIClient()
    balance_info = api.get_balance()

    # --- 1. Parrainage (Filleuls & Parrains) ---
    mentors_qs = Mentor.objects.all()
    mentees_qs = Mentee.objects.all()
    mentees_paid = mentees_qs.filter(is_paid=True)
    mentees_pay_later = mentees_qs.filter(is_paid=False, pay_later=True)
    parrainage_encaisse = sum(float(m.amount or 0) for m in mentees_paid) + sum(float(m.amount or 0) for m in mentors_qs.filter(is_paid=True))
    parrainage_attente = sum(float(m.amount or 0) for m in mentees_pay_later)

    # --- 2. Miss & Master (Votes obligatoirement payés 100 F/voix) ---
    votes_completed = CofestiVote.objects.filter(edition=edition, status='completed')
    votes_encaisse = sum(float(v.amount or 0) for v in votes_completed)
    total_votes_count = sum(int(v.vote_count or 0) for v in votes_completed)
    cand_pending = CofestiCandidate.objects.filter(edition=edition, is_approved=False).count()
    cand_approved = CofestiCandidate.objects.filter(edition=edition, is_approved=True).count()

    # --- 3. Sports & Gaming (CofestiTeam) ---
    teams_all = CofestiTeam.objects.filter(tournament__edition=edition).select_related('tournament')
    teams_paid = [t for t in teams_all if t.is_confirmed and (t.tournament.registration_fee or 0) > 0]
    teams_pay_later = [t for t in teams_all if not t.is_confirmed and (t.tournament.registration_fee or 0) > 0]
    sports_encaisse = sum(float(t.tournament.registration_fee or 0) for t in teams_paid)
    sports_attente = sum(float(t.tournament.registration_fee or 0) for t in teams_pay_later)

    # --- 4. Pique-Niques & Cinéma ---
    picnic_bookings = CofestiPicnicBooking.objects.filter(picnic__edition=edition).select_related('picnic')
    picnics_paid = [b for b in picnic_bookings if b.is_paid]
    picnics_pay_later = [b for b in picnic_bookings if not b.is_paid]
    picnics_encaisse = sum(float(b.picnic.price or 0) for b in picnics_paid)
    picnics_attente = sum(float(b.picnic.price or 0) for b in picnics_pay_later)

    # --- 5. Activités (Appel à Projets, Castings, Meilleur Délégué & autres) ---
    projets_count = EventActivityApplication.objects.filter(activity__slug='cofesti-appel-a-projets').count()
    castings_count = EventActivityApplication.objects.filter(activity__slug='cofesti-castings-artistiques').count()
    delegues_count = EventActivityApplication.objects.filter(activity__slug='cofesti-meilleur-delegue').count()
    other_apps = EventActivityApplication.objects.exclude(
        activity__slug__in=['cofesti-appel-a-projets', 'cofesti-castings-artistiques', 'cofesti-meilleur-delegue']
    )
    apps_encaisse = sum(float(a.amount or 0) for a in other_apps.filter(is_paid=True))
    apps_attente = sum(float(a.amount or 0) for a in other_apps.filter(is_paid=False, pay_later=True))

    # --- Synthèse par activité ---
    activities_breakdown = [
        {
            'name': 'Soirée de Parrainage & Gala',
            'inscrits': mentors_qs.count() + mentees_qs.count(),
            'detail': f"{mentees_qs.count()} filleuls · {mentors_qs.count()} parrains (gratuits)",
            'payes': mentees_paid.count(),
            'pay_later': mentees_pay_later.count(),
            'encaisse': parrainage_encaisse,
            'attente': parrainage_attente,
            'admin_url': '/admin/main/mentee/',
        },
        {
            'name': 'Élection Miss & Master (Votes 100F)',
            'inscrits': cand_approved + cand_pending,
            'detail': f"{cand_approved} validés · {cand_pending} en attente · {total_votes_count} voix",
            'payes': votes_completed.count(),
            'pay_later': 0,
            'encaisse': votes_encaisse,
            'attente': 0,
            'admin_url': '/admin/main/cofesticandidate/',
        },
        {
            'name': 'Tournois Football, Sports & Gaming',
            'inscrits': teams_all.count(),
            'detail': f"{len(teams_paid)} réglés · {len(teams_pay_later)} en attente",
            'payes': len(teams_paid),
            'pay_later': len(teams_pay_later),
            'encaisse': sports_encaisse,
            'attente': sports_attente,
            'admin_url': '/admin/main/cofestiteam/',
        },
        {
            'name': 'Pique-Niques & Cinéma',
            'inscrits': picnic_bookings.count(),
            'detail': f"{len(picnics_paid)} payés · {len(picnics_pay_later)} à recouvrer",
            'payes': len(picnics_paid),
            'pay_later': len(picnics_pay_later),
            'encaisse': picnics_encaisse,
            'attente': picnics_attente,
            'admin_url': '/admin/main/cofestipicnicbooking/',
        },
        {
            'name': 'Appel à Projets, Castings & Délégués',
            'inscrits': projets_count + castings_count + delegues_count,
            'detail': f"{projets_count} projets · {castings_count} castings · {delegues_count} délégués",
            'payes': projets_count + castings_count + delegues_count,
            'pay_later': 0,
            'encaisse': apps_encaisse,
            'attente': apps_attente,
            'admin_url': '/admin/main/eventactivityapplication/',
        },
    ]

    total_inscrits = sum(x['inscrits'] for x in activities_breakdown)
    total_encaisse = sum(x['encaisse'] for x in activities_breakdown)
    total_attente = sum(x['attente'] for x in activities_breakdown)

    payouts = CofestiPayout.objects.all()[:25]
    total_retire = sum(float(p.amount or 0) for p in CofestiPayout.objects.filter(status__in=['completed', 'initiated', 'pending']))

    tournaments = CofestiSportTournament.objects.filter(edition=edition).order_by('order')
    picnics = CofestiPicnic.objects.filter(edition=edition).order_by('order')

    chart_data = {
        'labels': [x['name'] for x in activities_breakdown],
        'encaisse': [x['encaisse'] for x in activities_breakdown],
        'attente': [x['attente'] for x in activities_breakdown],
    }

    context = {
        'edition': edition,
        'balance_info': balance_info,
        'locked_accounts': LOCKED_TREASURY_ACCOUNTS,
        'activities_breakdown': activities_breakdown,
        'total_inscrits': total_inscrits,
        'total_encaisse': total_encaisse,
        'total_attente': total_attente,
        'total_retire': total_retire,
        'payouts': payouts,
        'tournaments': tournaments,
        'picnics': picnics,
        'chart_json': json.dumps(chart_data),
    }
    return render(request, 'main/cofesti/admin_dashboard.html', context)


@staff_member_required
def cofesti_admin_toggle(request):
    """Ouvrir/Fermer en 1 clic les inscriptions ou votes d'un pôle, d'un tournoi ou d'un pique-nique."""
    if request.method == 'POST':
        target_type = request.POST.get('target_type')
        target_id = request.POST.get('target_id')
        edition = _get_cofesti_edition()

        if target_type == 'edition_flag':
            allowed = {
                'miss_master_voting_open',
                'sports_registrations_open',
                'games_registrations_open',
                'picnics_booking_open',
                'sponsorship_registrations_open',
            }
            if target_id in allowed:
                current_val = getattr(edition, target_id)
                setattr(edition, target_id, not current_val)
                edition.save(update_fields=[target_id])
                messages.success(request, f"Statut « {target_id} » mis à jour : {'OUVERT' if not current_val else 'FERMÉ'}.")
        elif target_type == 'tournament' and target_id:
            t = get_object_or_404(CofestiSportTournament, id=target_id)
            t.is_open = not t.is_open
            t.save(update_fields=['is_open'])
            messages.success(request, f"Tournoi « {t.title} » : inscriptions {'OUVERTES' if t.is_open else 'FERMÉES'}.")
        elif target_type == 'picnic' and target_id:
            p = get_object_or_404(CofestiPicnic, id=target_id)
            p.is_active = not p.is_active
            p.save(update_fields=['is_active'])
            messages.success(request, f"Sortie « {p.theme} » : réservations {'OUVERTES' if p.is_active else 'FERMÉES'}.")

    return redirect('cofesti_admin_dashboard')


@staff_member_required
def cofesti_admin_payout(request):
    """Initie un retrait sécurisé Propenta Pay V2 STRICTEMENT vers le numéro verrouillé de la trésorière."""
    from .models import CofestiPayout
    from .propenta_service import PropentaPayAPIClient, LOCKED_TREASURY_ACCOUNTS

    if request.method == 'POST':
        method = (request.POST.get('method') or '').upper().strip()
        raw_amount = (request.POST.get('amount') or '').strip()
        notes = (request.POST.get('notes') or '').strip()

        if method not in LOCKED_TREASURY_ACCOUNTS:
            messages.error(request, "Opérateur non autorisé.")
            return redirect('cofesti_admin_dashboard')

        try:
            amount_int = int(float(raw_amount))
            if amount_int < 100:
                raise ValueError()
        except Exception:
            messages.error(request, "Veuillez saisir un montant valide (minimum 100 FCFA).")
            return redirect('cofesti_admin_dashboard')

        account = LOCKED_TREASURY_ACCOUNTS[method]
        api = PropentaPayAPIClient()
        res = api.treasury_payout(method=method, amount=amount_int)

        payout = CofestiPayout.objects.create(
            method=method,
            recipient_name=account['recipient_name'],
            recipient_phone=account['phone'],
            amount=Decimal(str(amount_int)),
            transaction_ref=res.get('transaction_ref', ''),
            external_tx_id=res.get('external_tx_id', ''),
            status='initiated' if res.get('success') else 'failed',
            error_reason='' if res.get('success') else str(res.get('error', '')),
            initiated_by=request.user,
            notes=notes or f"Retrait Trésorerie {account['label']}",
        )

        if res.get('success'):
            messages.success(
                request,
                f"Retrait de {amount_int:,} FCFA initié avec succès vers {account['recipient_name']} ({account['display_phone']}, {account['label']}). Réf : {payout.transaction_ref}."
            )
        else:
            messages.error(
                request,
                f"Échec du retrait vers {account['recipient_name']} ({account['display_phone']}) : {res.get('error', 'Erreur Propenta Pay')}."
            )

    return redirect('cofesti_admin_dashboard')


@staff_member_required
def cofesti_admin_payout_refresh(request, payout_id):
    """Actualise le statut d'un retrait via GET /api/v2/transactions/{ref}/status."""
    from .models import CofestiPayout
    from .propenta_service import PropentaPayAPIClient

    payout = get_object_or_404(CofestiPayout, id=payout_id)
    if payout.transaction_ref:
        api = PropentaPayAPIClient()
        res = api.check_status(payout.transaction_ref)
        if res.get('success'):
            st = (res.get('status') or '').upper()
            if st in ('SUCCESS', 'COMPLETED', 'SUCCESSFUL', 'PAID'):
                payout.status = 'completed'
            elif st in ('FAILED', 'REJECTED', 'CANCELLED'):
                payout.status = 'failed'
            else:
                payout.status = 'pending'
            payout.save(update_fields=['status', 'updated_at'])
            messages.info(request, f"Statut du retrait {payout.transaction_ref} actualisé : {payout.get_status_display()}.")
        else:
            messages.warning(request, f"Impossible d'actualiser le statut : {res.get('error', '')}")
    return redirect('cofesti_admin_dashboard')

def cofesti_committee(request, year=None):
    """Page du Comité d'Organisation Officiel COFESTI"""
    edition = _get_cofesti_edition(year)
    bureau = edition.committee_members.filter(bloc='bloc1').order_by('order')
    membres = edition.committee_members.filter(bloc='bloc2').order_by('order')
    
    context = {
        'edition': edition,
        'bureau': bureau,
        'membres': membres,
    }
    return render(request, 'main/cofesti/committee.html', context)

# --- API & FORM HANDLERS ---

@csrf_exempt
def cofesti_vote_initiate(request):
    """Initier un vote COFESTI (100 FCFA/voix via Freemopay Mobile Money)"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Méthode non autorisée'}, status=405)
        
    try:
        candidate_id = request.POST.get('candidate_id')
        vote_count = int(request.POST.get('vote_count', 1))
        phone = request.POST.get('phone', '').strip()
        voter_name = request.POST.get('voter_name', '').strip()
        operator = request.POST.get('operator', '').strip()
        
        if not candidate_id or not phone or vote_count < 1:
            return JsonResponse({'success': False, 'error': 'Veuillez renseigner un candidat, un numéro et au moins 1 voix.'}, status=400)
            
        candidate = get_object_or_404(CofestiCandidate, id=candidate_id)
        edition = candidate.edition
        
        # Vérification si les votes sont ouverts
        if candidate.contest_type in ['miss', 'master'] and not edition.miss_master_voting_open:
            return JsonResponse({'success': False, 'error': 'Les votes pour ce concours sont actuellement clôturés.'}, status=403)
        elif candidate.contest_type == 'voice' and not edition.the_voice_voting_open:
            return JsonResponse({'success': False, 'error': 'Les votes pour The Voice sont actuellement clôturés.'}, status=403)
            
        from decimal import Decimal
        unit_price = edition.vote_unit_price or Decimal('100.00')
        amount = vote_count * unit_price
        
        transaction_id = f"COFESTIVOTE-{uuid.uuid4().hex[:10].upper()}"
        
        vote = CofestiVote.objects.create(
            edition=edition,
            candidate=candidate,
            vote_count=vote_count,
            amount=amount,
            voter_name=voter_name,
            voter_phone=phone,
            operator=operator,
            transaction_id=transaction_id,
            status='pending',
            ip_address=request.META.get('REMOTE_ADDR')
        )
        
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        result = processor.process_vote_payment(vote)
        
        if result.get('success'):
            return JsonResponse({
                'success': True,
                'transaction_id': transaction_id,
                'amount': float(amount),
                'candidate_name': candidate.name,
                'message': result.get('message', 'Paiement initié. Veuillez composer votre code secret sur votre téléphone.')
            })
        else:
            vote.status = 'failed'
            vote.save()
            return JsonResponse({
                'success': False,
                'error': result.get('error', 'Échec de l\'initiation du paiement Mobile Money.'),
                'transaction_id': transaction_id
            })
    except Exception as e:
        logger.error(f"[COFESTI_VOTE] Erreur: {e}", exc_info=True)
        return JsonResponse({'success': False, 'error': str(e)}, status=500)

def cofesti_vote_status_check(request, transaction_id):
    """Vérifier le statut du vote COFESTI (polling AJAX)"""
    vote = get_object_or_404(CofestiVote, transaction_id=transaction_id)
    
    if vote.status == 'processing':
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        check = processor.verify_payment_status(vote)
        if check.get('success') and check.get('status') == 'completed':
            processor.confirm_payment(vote)
            
    return JsonResponse({
        'status': vote.status,
        'is_confirmed': vote.status == 'completed',
        'candidate_name': vote.candidate.name,
        'vote_count': vote.vote_count,
        'votes_total': vote.candidate.votes_count
    })

def cofesti_vote_complete(request, transaction_id):
    """Page de confirmation finale de vote COFESTI"""
    vote = get_object_or_404(CofestiVote, transaction_id=transaction_id)
    return render(request, 'main/cofesti/vote_complete.html', {'vote': vote})

def cofesti_team_register(request):
    """Inscription d'une équipe ou d'un participant à un tournoi COFESTI (avec option Payer plus tard)"""
    if request.method == 'POST':
        tournament_id = request.POST.get('tournament_id')
        name = request.POST.get('name', '').strip()
        level_or_class = request.POST.get('level_or_class', '').strip() or 'Informatique UY1'
        captain_name = request.POST.get('captain_name', '').strip()
        captain_phone = request.POST.get('captain_phone', '').strip()
        captain_email = request.POST.get('captain_email', '').strip()
        players_list = request.POST.get('players_list', '').strip()
        pay_later = str(request.POST.get('pay_later', '')).lower() in ('1', 'true', 'on', 'yes')
        is_ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')
        
        tournament = get_object_or_404(CofestiSportTournament, id=tournament_id)
        if not tournament.is_open:
            err = f"Les inscriptions pour « {tournament.title} » sont actuellement fermées."
            if is_ajax:
                return JsonResponse({'success': False, 'error': err})
            messages.error(request, err)
            return redirect('cofesti_sports')

        is_free = (tournament.registration_fee or 0) <= 0
        tx_id = f"SPORT-{uuid.uuid4().hex[:8].upper()}"
        team = CofestiTeam.objects.create(
            tournament=tournament,
            name=name,
            level_or_class=level_or_class,
            captain_name=captain_name,
            captain_phone=captain_phone,
            captain_email=captain_email,
            players_list=players_list,
            is_confirmed=is_free,
            pay_later=(pay_later and not is_free),
            transaction_id=tx_id,
        )
        if is_free:
            msg = f"Félicitations ! '{name}' est officiellement inscrit(e) gratuitement à {tournament.title} (Réf : {tx_id})."
        elif pay_later:
            msg = f"'{name}' a été enregistré(e) à {tournament.title} avec l'option « Payer plus tard » (Réf : {tx_id}). Non payé : veuillez contacter le comité d'organisation afin de régler votre participation avant la date."
        else:
            from .propenta_service import PropentaPaymentProcessor
            processor = PropentaPaymentProcessor()
            res = processor.initiate_payment(
                amount=int(tournament.registration_fee),
                phone_number=captain_phone,
                description=f"COFESTI {tournament.title} - {name}",
                external_id=tx_id,
            )
            if res.get('success'):
                msg = f"Inscription '{name}' enregistrée (Réf : {tx_id}). Une demande de paiement Mobile Money de {int(tournament.registration_fee):,} FCFA a été envoyée au {captain_phone}."
            else:
                msg = f"Inscription '{name}' enregistrée (Réf : {tx_id}), mais le paiement automatique n'a pas abouti ({res.get('error', '')}). Vous pourrez régler auprès du comité d'organisation."

        from .utils import make_qr_data_uri, send_team_pass_email
        pdf_url = reverse('cofesti_team_pass_pdf', kwargs={'team_id': team.id})
        abs_pdf_url = request.build_absolute_uri(pdf_url)
        qr_data_uri = make_qr_data_uri(abs_pdf_url)
        email_sent = False
        try:
            email_sent = send_team_pass_email(team)
        except Exception:
            pass

        if is_ajax:
            return JsonResponse({
                'success': True,
                'transaction_id': tx_id,
                'message': msg,
                'pdf_url': pdf_url,
                'qr_data_uri': qr_data_uri,
                'team_name': team.name,
                'tournament_title': tournament.title,
                'captain_name': team.captain_name,
                'is_paid': team.is_confirmed,
                'email': captain_email,
                'email_sent': email_sent,
            })
        messages.success(request, msg)
        return redirect('cofesti_sports')
        
    return redirect('cofesti_sports')

def cofesti_team_pass_pdf(request, team_id):
    """Téléchargement direct du Pass Équipe Sports & Gaming COFESTI au format PDF."""
    team = get_object_or_404(CofestiTeam.objects.select_related('tournament'), pk=team_id)
    from .utils import render_team_pass_pdf
    verify_url = request.build_absolute_uri(reverse('cofesti_team_pass_pdf', kwargs={'team_id': team.id}))
    pdf_buf = render_team_pass_pdf(team, verify_url)
    safe_name = (team.name or f"Equipe_{team.id}").replace(' ', '_')
    resp = HttpResponse(pdf_buf.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'attachment; filename="Pass_Equipe_COFESTI_{safe_name}.pdf"'
    return resp

def cofesti_picnic_book(request):
    """Réservation d'un pass pour un pique-nique & cinéma (avec génération billet PDF, affichage direct & envoi e-mail)"""
    if request.method == 'POST':
        picnic_id = request.POST.get('picnic_id')
        full_name = (request.POST.get('full_name') or request.POST.get('name') or '').strip()
        phone = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip()
        level = request.POST.get('level', '').strip()
        pay_later = str(request.POST.get('pay_later', '')).lower() in ('1', 'true', 'on', 'yes')
        
        picnic = get_object_or_404(CofestiPicnic, id=picnic_id)
        if not picnic.is_active:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': "Les réservations pour cette sortie sont actuellement fermées."})
            messages.error(request, "Les réservations pour cette sortie sont actuellement fermées.")
            return redirect('cofesti_picnics')

        code = f"PIQ-{uuid.uuid4().hex[:6].upper()}"
        tx_id = f"PICNIC-{uuid.uuid4().hex[:8].upper()}"
        
        booking = CofestiPicnicBooking.objects.create(
            picnic=picnic,
            full_name=full_name,
            phone=phone,
            email=email,
            level=level,
            ticket_code=code,
            is_paid=False,
            pay_later=pay_later,
            transaction_id=tx_id,
        )
        if pay_later:
            msg = f"Pass {code} enregistré avec l'option « Payer plus tard ». Non payé, veuillez contacter le comité d'organisation afin de payer votre billet ({int(picnic.price):,} FCFA) avant la date."
        else:
            from .propenta_service import PropentaPaymentProcessor
            processor = PropentaPaymentProcessor()
            res = processor.initiate_payment(
                amount=int(picnic.price),
                phone_number=phone,
                description=f"Pique-Nique COFESTI - {picnic.theme}",
                external_id=tx_id,
            )
            if res.get('success'):
                msg = f"Pass {code} réservé ! Une demande de paiement de {int(picnic.price):,} FCFA a été envoyée sur {phone}. Validez avec votre code secret Mobile Money."
            else:
                msg = f"Pass {code} réservé. Le paiement en ligne n'a pas pu être déclenché ({res.get('error', '')}). Vous pouvez régler auprès du comité d'organisation avant la date."

        from .utils import _format_french_date, make_qr_data_uri, send_picnic_pass_email
        pass_url = reverse('cofesti_picnic_pass', kwargs={'ticket_code': code})
        pdf_url = reverse('cofesti_picnic_pass_pdf', kwargs={'ticket_code': code})
        abs_pass_url = request.build_absolute_uri(pass_url)
        qr_data_uri = make_qr_data_uri(abs_pass_url)
        date_label = f"{_format_french_date(picnic.picnic_date, include_weekday=True)} • 14h00 - 22h00"

        email_sent = False
        try:
            email_sent = send_picnic_pass_email(booking)
        except Exception:
            pass

        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
            return JsonResponse({
                'success': True,
                'ticket_code': code,
                'message': msg,
                'pay_later': pay_later,
                'is_paid': booking.is_paid,
                'pass_url': pass_url,
                'pdf_url': pdf_url,
                'qr_data_uri': qr_data_uri,
                'full_name': booking.full_name,
                'theme': picnic.theme,
                'date_label': date_label,
                'location': picnic.location,
                'price': int(picnic.price or 0),
                'email': email,
                'email_sent': email_sent,
            })
        messages.success(request, msg)
        return redirect('cofesti_picnic_pass', ticket_code=code)
        
    return redirect('cofesti_picnics')

def cofesti_picnic_pass(request, ticket_code):
    """Page dédiée affichant le billet officiel Pique-nique à l'écran avec QR code, PDF et renvoi e-mail."""
    booking = get_object_or_404(CofestiPicnicBooking.objects.select_related('picnic'), ticket_code=ticket_code)
    from .utils import _format_french_date, make_qr_data_uri, send_picnic_pass_email
    if request.method == 'POST' and request.POST.get('action') == 'resend_email':
        if booking.email:
            send_picnic_pass_email(booking)
            messages.success(request, f"Une copie PDF de votre billet {booking.ticket_code} a été renvoyée à {booking.email}.")
        else:
            messages.warning(request, "Aucune adresse e-mail associée à ce billet.")
        return redirect('cofesti_picnic_pass', ticket_code=booking.ticket_code)

    abs_pass_url = request.build_absolute_uri(reverse('cofesti_picnic_pass', kwargs={'ticket_code': booking.ticket_code}))
    qr_data_uri = make_qr_data_uri(abs_pass_url)
    date_label = f"{_format_french_date(booking.picnic.picnic_date, include_weekday=True)} • 14h00 - 22h00"
    return render(request, 'main/cofesti/picnic_pass.html', {
        'booking': booking,
        'picnic': booking.picnic,
        'qr_data_uri': qr_data_uri,
        'date_label': date_label,
        'pdf_url': reverse('cofesti_picnic_pass_pdf', kwargs={'ticket_code': booking.ticket_code}),
    })

def cofesti_picnic_pass_pdf(request, ticket_code):
    """Téléchargement direct du Billet PDF Pique-nique COFESTI 2026."""
    booking = get_object_or_404(CofestiPicnicBooking.objects.select_related('picnic'), ticket_code=ticket_code)
    from .utils import render_picnic_pass_pdf
    abs_pass_url = request.build_absolute_uri(reverse('cofesti_picnic_pass', kwargs={'ticket_code': booking.ticket_code}))
    pdf_buf = render_picnic_pass_pdf(booking, abs_pass_url)
    resp = HttpResponse(pdf_buf.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'attachment; filename="Billet_PiqueNique_{booking.ticket_code}.pdf"'
    return resp

def cofesti_sponsorship_register(request):
    """Inscription pour la Soirée de Parrainage & Gala (Parrain & Co-parrain GRATUITS)"""
    if request.method == 'POST':
        role_type = request.POST.get('role_type') # mentee or mentor
        full_name = request.POST.get('full_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip()
        level = request.POST.get('level', '').strip()
        specialty_or_wish = request.POST.get('specialty_or_wish', '').strip()
        
        edition = CofestiEdition.get_current()
        amount = edition.mentee_gala_fee if role_type == 'mentee' else Decimal('0.00')
        code = f"GALA-{uuid.uuid4().hex[:6].upper()}"
        
        reg = CofestiSponsorshipRegistration.objects.create(
            edition=edition,
            role_type=role_type,
            full_name=full_name,
            phone=phone,
            email=email,
            level=level,
            specialty_or_wish=specialty_or_wish,
            amount=amount,
            ticket_code=code,
            is_confirmed=False
        )
        messages.success(request, f"Félicitations {full_name} ! Votre inscription pour la Soirée de Parrainage a été enregistrée (Billet {code}).")
        return redirect('cofesti_sponsorship')
        
    return redirect('cofesti_sponsorship')


# =============================================================================
# EVENT ACTIVITIES & APPLICATIONS VIEWS
# =============================================================================
from .models import EventActivity, EventActivityApplication
from .forms import EventActivityApplicationForm

def activity_detail(request, slug):
    """Page détaillée d'une activité d'événement avec formulaire dynamique (Individuel, Équipe, Gaming)"""
    activity = EventActivity.objects.filter(slug=slug).first()
    if not activity and str(slug).isdigit():
        activity = EventActivity.objects.filter(pk=int(slug)).first()
    if not activity:
        activity = EventActivity.objects.filter(is_active=True).first()
        if activity:
            return redirect('activity_detail', slug=activity.slug)
        messages.info(request, _("Cette activité n'est pas disponible actuellement."))
        return redirect('events')
    event = activity.event
    
    other_activities = event.activities.filter(is_active=True).exclude(pk=activity.pk).order_by('date_activity')[:3]
    recent_events = Event.objects.filter(is_active=True).exclude(pk=event.pk).order_by('-date_event')[:4]
    
    if request.method == 'POST':
        if not activity.is_active or activity.is_full:
            messages.error(request, _("Désolé, les inscriptions pour cette activité sont closes ou le quota maximal a été atteint."))
            return redirect('activity_detail', slug=slug)
            
        form = EventActivityApplicationForm(request.POST, activity=activity)
        if form.is_valid():
            app = form.save(commit=False)
            app.activity = activity
            app.amount = activity.price
            app.transaction_id = f"ACTIVITYPAY-{uuid.uuid4().hex[:10].upper()}"
            
            # Si gratuit : confirmation immédiate
            if activity.price <= 0:
                app.is_paid = True
                app.status = 'confirmed'
                app.save()
                messages.success(request, _("Félicitations ! Votre inscription à l'activité \"%(title)s\" est confirmée avec succès.") % {'title': activity.title})
                return redirect('activity_application_status', uuid=app.uuid)
            elif getattr(app, 'pay_later', False):
                app.is_paid = False
                app.status = 'pay_later'
                app.save()
                messages.success(request, _("Félicitations ! Votre inscription à l'activité \"%(title)s\" a été enregistrée avec l'option « Payer plus tard ». Veuillez contacter le comité d'organisation afin de régler votre participation avant la date.") % {'title': activity.title})
                return redirect('activity_application_status', uuid=app.uuid)
            else:
                # Si payant : initiation du paiement Mobile Money via Propenta Pay
                app.status = 'pending'
                app.is_paid = False
                app.save()
                
                from .propenta_service import PropentaPaymentProcessor
                processor = PropentaPaymentProcessor()
                res = processor.process_activity_payment(app)
                
                if res.get('success'):
                    messages.info(request, _("Une demande de paiement a été envoyée sur votre téléphone (%(phone)s). Veuillez composer votre code secret.") % {'phone': app.phone})
                else:
                    messages.warning(request, _("Le paiement automatique n'a pas pu être finalisé : %(err)s. Vous pouvez réessayer ci-dessous.") % {'err': res.get('error', '')})
                
                return redirect('activity_application_status', uuid=app.uuid)
        else:
            messages.error(request, _("Veuillez corriger les erreurs indiquées dans le formulaire."))
    else:
        form = EventActivityApplicationForm(activity=activity)
        
    context = {
        'activity': activity,
        'event': event,
        'form': form,
        'other_activities': other_activities,
        'recent_events': recent_events,
    }
    return render(request, 'main/activity_detail.html', context)


def activity_application_status(request, uuid):
    """Page de confirmation et suivi du statut d'une candidature à une activité"""
    application = EventActivityApplication.objects.filter(uuid=uuid).first()
    if not application:
        messages.info(request, _("Candidature introuvable ou expirée."))
        return redirect('events')
    activity = application.activity
    
    # Vérification asynchrone du statut si en attente (et non pay_later)
    if application.status == 'pending' and not application.is_paid and not getattr(application, 'pay_later', False) and activity.price > 0:
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        # Mock/Vérification
        vote_like = type('Obj', (object,), {
            'transaction_id': application.transaction_id,
            'payment_reference': application.payment_reference,
            'phone': application.phone
        })()
        check = processor.verify_payment_status(vote_like)
        if check.get('success') and check.get('status') == 'completed':
            processor.confirm_activity_payment(application)
            application.refresh_from_db()
            
    context = {
        'application': application,
        'activity': activity,
        'event': activity.event,
    }
    return render(request, 'main/activity_application_status.html', context)


def activity_payment_cancel(request, uuid):
    """Annulation d'une candidature ou d'un paiement en attente"""
    application = get_object_or_404(EventActivityApplication, uuid=uuid)
    if application.status == 'pending':
        application.status = 'cancelled'
        application.save(update_fields=['status'])
        messages.info(request, _("Votre demande d'inscription a été annulée. Vous pouvez soumettre une nouvelle candidature quand vous le souhaitez."))
    return redirect('activity_detail', slug=application.activity.slug)


def api_activity_payment_status(request, transaction_id):
    """Endpoint AJAX pour interroger le statut de paiement d'une activité"""
    app = get_object_or_404(EventActivityApplication, transaction_id=transaction_id)
    
    if app.status == 'pending' and not app.is_paid:
        from .propenta_service import PropentaPaymentProcessor
        processor = PropentaPaymentProcessor()
        vote_like = type('Obj', (object,), {
            'transaction_id': app.transaction_id,
            'payment_reference': app.payment_reference,
            'phone': app.phone
        })()
        check = processor.verify_payment_status(vote_like)
        if check.get('success') and check.get('status') == 'completed':
            processor.confirm_activity_payment(app)
            app.refresh_from_db()

    return JsonResponse({
        'status': app.status,
        'is_paid': app.is_paid,
        'is_confirmed': app.status == 'confirmed',
        'full_name': app.full_name,
        'activity_title': app.activity.title
    })





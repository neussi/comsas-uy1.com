from django.db import models
from django.contrib.auth.models import User
from ckeditor.fields import RichTextField
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
import uuid

class Member(models.Model):
    """Modèle pour les membres de l'association"""
    MEMBER_TYPES = [
        ('founder', 'Membre Fondateur'),
        ('bureau', 'Membre du Bureau'),
        ('conseil', 'Conseiller'),
        ('simple', 'Membre Simple'),
    ]
    
    LEVEL_CHOICES = [
        ('L1', 'Licence 1'),
        ('L2', 'Licence 2'),
        ('L3', 'Licence 3'),
        ('ICT-L1', 'ICT-L1'),
        ('ICT-L2', 'ICT-L2'),
        ('ICT-L3', 'ICT-L3'),
        ('M1', 'Master 1'),
        ('M2', 'Master 2'),
        ('PhD', 'Doctorat'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    nom_prenom = models.CharField(max_length=200, verbose_name="Nom et Prénom")
    date_naissance = models.DateField(verbose_name="Date de naissance", blank=True, null=True)
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance", blank=True, null=True)
    niveau = models.CharField(max_length=20, choices=LEVEL_CHOICES, verbose_name="Niveau", blank=True, null=True)
    promotion = models.CharField(max_length=20, verbose_name="Promotion (année de sortie)", blank=True, null=True)
    telephone = models.CharField(max_length=20, verbose_name="Numéro de téléphone")
    email = models.EmailField(verbose_name="Adresse e-mail")
    matricule = models.CharField(max_length=20, unique=True, null=True, blank=True, verbose_name="Matricule Étudiant")
    profession = models.CharField(max_length=200, verbose_name="Profession actuelle", blank=True, null=True)
    adresse = models.TextField(verbose_name="Adresse actuelle", blank=True, null=True)
    member_type = models.CharField(max_length=20, choices=MEMBER_TYPES, default='simple')
    poste_bureau = models.CharField(max_length=100, blank=True, null=True, verbose_name="Poste au bureau")
    photo = models.ImageField(upload_to='members/', blank=True, null=True)
    bio = RichTextField(blank=True, null=True, verbose_name="Biographie")
    
    # Portfolio fields
    portfolio_slug = models.SlugField(unique=True, blank=True, null=True, verbose_name="Slug Portfolio")
    skills = models.TextField(blank=True, null=True, verbose_name="Compétences", help_text="Séparez par des virgules")
    technologies = models.TextField(blank=True, null=True, verbose_name="Technologies maîtrisées", help_text="Ex: Python, React, PostgreSQL")
    other_roles = models.TextField(blank=True, null=True, verbose_name="Autres casquettes", help_text="Ex: Designer, Rédacteur web, Graphiste")
    needs = models.TextField(blank=True, null=True, verbose_name="Besoins", help_text="Ex: Recherche de stage, Mentorat technique, Emploi")
    github_url = models.URLField(blank=True, null=True, verbose_name="Lien GitHub")
    linkedin_url = models.URLField(blank=True, null=True, verbose_name="Lien LinkedIn")
    twitter_url = models.URLField(blank=True, null=True, verbose_name="Lien Twitter/X")
    website_url = models.URLField(blank=True, null=True, verbose_name="Site Web personnel")
    portfolio_enabled = models.BooleanField(default=True, verbose_name="Activer le portfolio")
    
    is_active = models.BooleanField(default=False)
    date_adhesion = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Membre"
        verbose_name_plural = "Membres"
        ordering = ['nom_prenom']
    
    def __str__(self):
        return self.nom_prenom

    def save(self, *args, **kwargs):
        if not self.portfolio_slug:
            self.portfolio_slug = slugify(self.nom_prenom)
            # Ensure uniqueness
            original_slug = self.portfolio_slug
            counter = 1
            while Member.objects.filter(portfolio_slug=self.portfolio_slug).exists():
                self.portfolio_slug = f"{original_slug}-{counter}"
                counter += 1
        super().save(*args, **kwargs)

class Project(models.Model):
    """Modèle pour les projets de l'association"""
    STATUS_CHOICES = [
        ('planning', 'En planification'),
        ('ongoing', 'En cours'),
        ('completed', 'Terminé'),
        ('suspended', 'Suspendu'),
    ]
    
    title_fr = models.CharField(max_length=200, verbose_name="Titre (Français)")
    title_en = models.CharField(max_length=200, verbose_name="Titre (Anglais)")
    description_fr = RichTextField(verbose_name="Description (Français)")
    description_en = RichTextField(verbose_name="Description (Anglais)")
    image = models.ImageField(upload_to='projects/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planning')
    budget_required = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Budget requis (FCFA)")
    budget_collected = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Budget collecté (FCFA)")
    start_date = models.DateField(verbose_name="Date de début")
    end_date = models.DateField(blank=True, null=True, verbose_name="Date de fin")
    is_featured = models.BooleanField(default=False, verbose_name="Projet en vedette")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Projet"
        verbose_name_plural = "Projets"
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title_fr
    
    @property
    def progress_percentage(self):
        if self.budget_required > 0:
            return min((self.budget_collected / self.budget_required) * 100, 100)
        return 0

class Event(models.Model):
    """Modèle pour les événements"""
    title_fr = models.CharField(max_length=200, verbose_name="Titre (Français)")
    title_en = models.CharField(max_length=200, verbose_name="Titre (Anglais)")
    description_fr = RichTextField(verbose_name="Description (Français)")
    description_en = RichTextField(verbose_name="Description (Anglais)")
    image = models.ImageField(upload_to='events/', blank=True, null=True)
    date_event = models.DateTimeField(verbose_name="Date et heure de l'événement")
    location = models.CharField(max_length=200, verbose_name="Lieu")
    max_participants = models.IntegerField(blank=True, null=True, verbose_name="Nombre maximum de participants")
    registration_deadline = models.DateTimeField(verbose_name="Date limite d'inscription")
    is_featured = models.BooleanField(default=False, verbose_name="Événement en vedette")
    is_active = models.BooleanField(default=True, verbose_name="Actif")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Certificate Configuration
    certificate_enabled = models.BooleanField(default=True, verbose_name="Activer les attestations")
    certificate_title = models.CharField(max_length=200, default="CERTIFICAT", blank=True, verbose_name="Titre de l'attestation")
    certificate_subtitle = models.CharField(max_length=200, default="DE PARTICIPATION ET D'EXCELLENCE", blank=True, verbose_name="Sous-titre / Ruban de l'attestation")
    certificate_main_text = models.TextField(blank=True, verbose_name="Texte principal personnalisé", help_text="Texte central de l'attestation. Laissez vide pour utiliser le texte par défaut.")
    certificate_description = models.TextField(blank=True, verbose_name="Description pour l'attestation")
    certificate_location_text = models.CharField(max_length=150, default="Fait à Yaoundé, le", blank=True, verbose_name="Mention de date/lieu")
    
    # 1er Signataire (ex: Président COMSAS)
    certificate_president_name = models.CharField(max_length=100, default="Borel Henri NGUIMEZAP", verbose_name="Nom 1er signataire (Président COMSAS)")
    certificate_president_title = models.CharField(max_length=100, default="Le Président du COMS.A.S", verbose_name="Titre 1er signataire")
    president_signature = models.ImageField(upload_to='events/signatures/', blank=True, null=True, verbose_name="Signature/Cachet du Président")
    signatory1_is_digital = models.BooleanField(default=True, verbose_name="1er signataire numérique (avec signature et cachet)")
    
    # 2ème Signataire (ex: Chef de Département d'Informatique)
    second_signatory_enabled = models.BooleanField(default=False, verbose_name="Activer un 2ème signataire (ex: Chef de Département)")
    signatory2_name = models.CharField(max_length=100, default="", blank=True, verbose_name="Nom 2ème signataire")
    signatory2_title = models.CharField(max_length=100, default="Le Chef de Département d'Informatique", blank=True, verbose_name="Titre 2ème signataire")
    signatory2_signature = models.ImageField(upload_to='events/signatures/', blank=True, null=True, verbose_name="Signature 2ème signataire (optionnel)")
    signatory2_is_digital = models.BooleanField(default=False, verbose_name="Signature numérique pour le 2ème signataire", help_text="Décocher si la signature se fait en présentiel manuellement")
    
    # Disposition des signataires
    SIGNATORIES_LAYOUT = [
        ('sig1_left_sig2_right', '1er signataire à GAUCHE, 2ème à DROITE'),
        ('sig1_right_sig2_left', '1er signataire à DROITE, 2ème à GAUCHE'),
        ('centered', 'Centré (pour un seul signataire)'),
    ]
    signatories_position = models.CharField(max_length=30, choices=SIGNATORIES_LAYOUT, default='sig1_left_sig2_right', verbose_name="Disposition des signataires")
    
    # New: Partner Logos & Signature
    partner_logo_1 = models.ImageField(upload_to='events/partners/', blank=True, null=True, verbose_name="Logo Partenaire 1")
    partner_logo_2 = models.ImageField(upload_to='events/partners/', blank=True, null=True, verbose_name="Logo Partenaire 2")
    partner_logo_3 = models.ImageField(upload_to='events/partners/', blank=True, null=True, verbose_name="Logo Partenaire 3")
    
    # New: Status tracking for automated dispatch
    certificates_sent = models.BooleanField(default=False, verbose_name="Attestations envoyées par mail")
    
    # Badge Configuration
    badge_enabled = models.BooleanField(default=True, verbose_name="Activer les badges")
    badge_header_title = models.CharField(max_length=100, default="PASS OFFICIEL", blank=True, verbose_name="En-tête du badge")
    badge_role_default = models.CharField(max_length=50, default="PARTICIPANT", blank=True, verbose_name="Rôle par défaut sur le badge")

    # Ticket Configuration
    ticket_note = models.CharField(max_length=250, default="Billet officiel d'accès - Présentez ce ticket et votre pièce d'identité à l'entrée", blank=True, verbose_name="Consigne / Note sur le ticket")
    
    # Galerie
    gallery_album = models.ForeignKey('GalleryAlbum', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='events', verbose_name="Album galerie lié")

    # Compteurs participants modifiables par l'administrateur
    custom_registered_count = models.PositiveIntegerField(
        null=True, blank=True,
        verbose_name="Nombre d'inscrits personnalisé",
        help_text="Permet à l'administrateur de modifier ou surcharger le nombre d'inscrits affiché"
    )
    attendees_count = models.PositiveIntegerField(
        null=True, blank=True,
        verbose_name="Nombre réel de participants",
        help_text="Nombre effectif de participants ayant assisté à l'activité"
    )

    # Registration Code & Duration
    requires_registration_code = models.BooleanField(
        default=False,
        verbose_name="Code d'inscription requis (Présentiel)",
        help_text="Si activé, l'inscription requiert obligatoirement un code unique à 6 caractères distribué en présentiel"
    )
    duration_days = models.PositiveIntegerField(
        default=1,
        verbose_name="Durée de l'événement (en jours)",
        help_text="Nombre de jours de l'événement pour la feuille d'appel et de présence (ex: 1, 2, 3...)"
    )

    class Meta:
        verbose_name = "Événement"
        verbose_name_plural = "Événements"
        ordering = ['date_event']
    
    def __str__(self):
        return self.title_fr
    
    @property
    def is_registration_open(self):
        return timezone.now() < self.registration_deadline and self.is_active
    
    @property
    def registered_count(self):
        if self.custom_registered_count is not None:
            return self.custom_registered_count
        return self.eventregistration_set.filter(is_confirmed=True).count()

    @property
    def total_codes_count(self):
        return self.registration_codes.count()

    @property
    def used_codes_count(self):
        return self.registration_codes.filter(is_used=True).count()

    @property
    def available_codes_count(self):
        return self.registration_codes.filter(is_used=False).count()

class EventRegistration(models.Model):
    """Modèle pour les inscriptions aux événements"""
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    nom_prenom = models.CharField(max_length=200, verbose_name="Nom et Prénom")
    email = models.EmailField(verbose_name="Adresse e-mail")
    telephone = models.CharField(max_length=20, verbose_name="Numéro de téléphone")
    promotion = models.CharField(max_length=20, verbose_name="Promotion")
    message = models.TextField(blank=True, verbose_name="Message/Commentaire")
    photo = models.ImageField(upload_to='participants/photos/', blank=True, null=True, verbose_name="Photo du participant", help_text="Photo pour le badge (optionnel)")
    is_confirmed = models.BooleanField(default=False, verbose_name="Confirmé")
    registration_date = models.DateTimeField(auto_now_add=True)
    
    # Ticketing System
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    ticket_pdf = models.FileField(upload_to='tickets/pdfs/', blank=True, null=True, verbose_name="Ticket PDF")
    qr_code = models.ImageField(upload_to='tickets/qrcodes/', blank=True, null=True, verbose_name="Code QR")
    
    # Certificate
    certificate_pdf = models.FileField(upload_to='certificates/', blank=True, null=True, verbose_name="Attestation PDF")
    
    # Badge
    badge_pdf = models.FileField(upload_to='badges/', blank=True, null=True, verbose_name="Badge PDF")
    
    # Code d'inscription présentiel utilisé
    registration_code_entered = models.CharField(max_length=20, blank=True, null=True, verbose_name="Code d'inscription utilisé")
    
    # Présence & Participation finale validée
    has_participated = models.BooleanField(default=False, verbose_name="A effectivement participé")
    participation_validated_at = models.DateTimeField(null=True, blank=True, verbose_name="Date de validation de présence")
    congratulations_email_sent = models.BooleanField(default=False, verbose_name="Email de félicitations envoyé")

    class Meta:
        verbose_name = "Inscription à l'événement"
        verbose_name_plural = "Inscriptions aux événements"
        unique_together = ['event', 'email']
        ordering = ['-registration_date']
    
    def __str__(self):
        return f"{self.nom_prenom} - {self.event.title_fr}"

    def is_present_on_day(self, day_number):
        att = self.attendances.filter(day_number=day_number).first()
        return att.is_present if att else False

    @property
    def is_marked_present(self):
        """Vérifie si le participant a été marqué comme présent (émargé ou participation validée)"""
        if self.has_participated:
            return True
        return self.attendances.filter(is_present=True).exists()


class EventRegistrationCode(models.Model):
    """Codes d'inscription à usage unique pour les événements avec code présentiel"""
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='registration_codes', verbose_name="Événement")
    code = models.CharField(max_length=10, db_index=True, verbose_name="Code d'inscription (6 caractères)")
    is_used = models.BooleanField(default=False, db_index=True, verbose_name="Est utilisé")
    used_by = models.OneToOneField(
        EventRegistration,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='used_registration_code',
        verbose_name="Utilisé par"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Créé le")
    used_at = models.DateTimeField(null=True, blank=True, verbose_name="Utilisé le")

    class Meta:
        verbose_name = "Code d'inscription"
        verbose_name_plural = "Codes d'inscription"
        unique_together = ['event', 'code']
        ordering = ['is_used', '-created_at']

    def __str__(self):
        status = "Utilisé" if self.is_used else "Disponible"
        return f"{self.code} ({status}) - {self.event.title_fr}"

class EventAttendance(models.Model):
    """Feuille d'émargement et d'appel par jour pour chaque participant"""
    registration = models.ForeignKey(EventRegistration, on_delete=models.CASCADE, related_name='attendances', verbose_name="Inscription")
    day_number = models.PositiveIntegerField(default=1, verbose_name="Jour de l'événement")
    is_present = models.BooleanField(default=False, verbose_name="Présent")
    marked_at = models.DateTimeField(auto_now=True, verbose_name="Marqué le")

    class Meta:
        verbose_name = "Émargement / Présence"
        verbose_name_plural = "Émargements / Présences"
        unique_together = ['registration', 'day_number']
        ordering = ['day_number', 'registration__nom_prenom']

    def __str__(self):
        status = "Présent" if self.is_present else "Absent"
        return f"{self.registration.nom_prenom} - Jour {self.day_number}: {status}"


class EventActivity(models.Model):
    """Activité spécifique au sein d'un événement (Tournoi, Concours, Atelier, Hackathon, Gaming, etc.)"""
    ACTIVITY_TYPES = [
        ('individual', 'Individuelle standard'),
        ('team', 'Compétition en équipe'),
        ('gaming', 'Tournoi Gaming / E-Sport'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='activities', verbose_name="Événement parent")
    title = models.CharField(max_length=200, verbose_name="Titre de l'activité")
    slug = models.SlugField(max_length=220, blank=True, verbose_name="Slug URL")
    activity_type = models.CharField(max_length=20, choices=ACTIVITY_TYPES, default='individual', verbose_name="Type d'activité")
    image = models.ImageField(upload_to='events/activities/', blank=True, null=True, verbose_name="Visuel de l'activité")
    description = RichTextField(verbose_name="Description détaillée")
    date_activity = models.DateTimeField(verbose_name="Date et heure de l'activité")
    location = models.CharField(max_length=200, verbose_name="Lieu de l'activité")
    rules = models.TextField(blank=True, verbose_name="Règles, conditions et déroulement")
    max_participants = models.PositiveIntegerField(null=True, blank=True, verbose_name="Nombre maximum de participants/équipes")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Frais de participation (FCFA)")
    
    # Paramètres pour compétition en équipe
    min_team_size = models.PositiveIntegerField(default=1, verbose_name="Taille min d'équipe")
    max_team_size = models.PositiveIntegerField(default=5, verbose_name="Taille max d'équipe")
    
    # Paramètres pour tournoi gaming / e-sport
    game_title = models.CharField(max_length=100, blank=True, verbose_name="Nom du jeu (ex: FIFA 24, Tekken 8, COD)")
    platform = models.CharField(max_length=50, blank=True, verbose_name="Plateforme requise (ex: PC, PS5, Mobile)")
    
    is_active = models.BooleanField(default=True, verbose_name="Inscriptions ouvertes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Activité d'événement"
        verbose_name_plural = "Activités d'événements"
        ordering = ['date_activity', 'title']

    def __str__(self):
        return f"{self.title}, {self.event.title_fr}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(f"{self.event.title_fr}-{self.title}")
            slug = base_slug
            counter = 1
            while EventActivity.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def registered_count(self):
        return self.applications.filter(status__in=['pending', 'confirmed']).count()

    @property
    def remaining_places(self):
        if self.max_participants is None:
            return None
        rem = self.max_participants - self.registered_count
        return max(0, rem)

    @property
    def is_full(self):
        if self.max_participants is None:
            return False
        return self.remaining_places <= 0


class EventActivityApplication(models.Model):
    """Candidature / Inscription à une activité d'événement (Individuelle, Équipe ou Gaming)"""
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('confirmed', 'Confirmée'),
        ('pay_later', 'À régler plus tard (Auprès du comité)'),
        ('rejected', 'Rejetée'),
        ('cancelled', 'Annulée'),
    ]

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    activity = models.ForeignKey(EventActivity, on_delete=models.CASCADE, related_name='applications', verbose_name="Activité")
    
    # Données du candidat / responsable
    full_name = models.CharField(max_length=200, verbose_name="Nom et prénom")
    email = models.EmailField(verbose_name="Adresse e-mail")
    phone = models.CharField(max_length=20, verbose_name="Téléphone WhatsApp")
    level = models.CharField(max_length=50, blank=True, verbose_name="Promotion / Niveau")
    notes = models.TextField(blank=True, verbose_name="Commentaires / Motivations")
    
    # Données spécifiques équipe
    team_name = models.CharField(max_length=150, blank=True, verbose_name="Nom de l'équipe")
    captain_name = models.CharField(max_length=150, blank=True, verbose_name="Nom du capitaine")
    team_members = models.TextField(blank=True, verbose_name="Membres de l'équipe")
    team_size = models.PositiveIntegerField(default=1, verbose_name="Taille de l'équipe")
    
    # Données spécifiques gaming / e-sport
    gamer_tag = models.CharField(max_length=100, blank=True, verbose_name="Pseudo Gamer / Tag")
    game_name = models.CharField(max_length=100, blank=True, verbose_name="Jeu choisi")
    gaming_platform = models.CharField(max_length=50, blank=True, verbose_name="Plateforme de jeu")
    gaming_id = models.CharField(max_length=100, blank=True, verbose_name="Identifiant compte (PSN / Steam / Riot / etc.)")
    
    # Paiement (si activité payante)
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Montant payé / dû (FCFA)")
    transaction_id = models.CharField(max_length=100, unique=True, verbose_name="ID Unique de Transaction")
    payment_reference = models.CharField(max_length=100, blank=True, verbose_name="Référence Passerelle")
    is_paid = models.BooleanField(default=False, verbose_name="Paiement validé")
    pay_later = models.BooleanField(default=False, verbose_name="Payer plus tard (Règlement auprès du comité)")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Statut de la candidature")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Candidature Activité"
        verbose_name_plural = "Candidatures Activités"
        ordering = ['-created_at']

    def __str__(self):
        title = self.team_name if self.team_name else self.full_name
        return f"{title}, {self.activity.title} ({self.get_status_display()})"


class News(models.Model):
    """Modèle pour les actualités"""
    title_fr = models.CharField(max_length=200, verbose_name="Titre (Français)")
    title_en = models.CharField(max_length=200, verbose_name="Titre (Anglais)")
    content_fr = RichTextField(verbose_name="Contenu (Français)")
    content_en = RichTextField(verbose_name="Contenu (Anglais)")
    image = models.ImageField(upload_to='news/', blank=True, null=True)
    author = models.ForeignKey(Member, on_delete=models.SET_NULL, null=True, blank=True)
    is_published = models.BooleanField(default=False, verbose_name="Publié")
    is_featured = models.BooleanField(default=False, verbose_name="Article en vedette")
    publication_date = models.DateTimeField(verbose_name="Date de publication")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Actualité"
        verbose_name_plural = "Actualités"
        ordering = ['-publication_date']
    
    def __str__(self):
        return self.title_fr

class GalleryAlbum(models.Model):
    """Album photo pour regrouper les images"""
    title_fr = models.CharField(max_length=200, verbose_name="Titre (Français)")
    title_en = models.CharField(max_length=200, verbose_name="Titre (Anglais)")
    description_fr = models.TextField(blank=True, verbose_name="Description (Français)")
    description_en = models.TextField(blank=True, verbose_name="Description (Anglais)")
    cover_image = models.ImageField(upload_to='gallery/albums/', blank=True, null=True, verbose_name="Image de couverture")
    event_date = models.DateField(default=timezone.now, verbose_name="Date de l'événement")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Album Photo"
        verbose_name_plural = "Albums Photos"
        ordering = ['-event_date']

    def __str__(self):
        return self.title_fr

class Gallery(models.Model):
    """Modèle pour la galerie multimédia"""
    MEDIA_TYPES = [
        ('image', 'Image'),
        ('video', 'Vidéo'),
    ]
    
    title_fr = models.CharField(max_length=200, verbose_name="Titre (Français)")
    title_en = models.CharField(max_length=200, verbose_name="Titre (Anglais)")
    description_fr = models.TextField(blank=True, verbose_name="Description (Français)")
    description_en = models.TextField(blank=True, verbose_name="Description (Anglais)")
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPES, default='image')
    album = models.ForeignKey(GalleryAlbum, on_delete=models.CASCADE, related_name='images', verbose_name="Album", null=True, blank=True)
    event = models.ForeignKey('Event', on_delete=models.SET_NULL, null=True, blank=True, related_name='gallery_media', verbose_name="Événement associé")
    image = models.ImageField(upload_to='gallery/images/', blank=True, null=True)
    video_url = models.URLField(blank=True, null=True, verbose_name="URL de la vidéo")
    video_file = models.FileField(upload_to='gallery/videos/', blank=True, null=True)
    is_featured = models.BooleanField(default=False, verbose_name="En vedette")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Média interactif"
        verbose_name_plural = "Médias interactifs"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title_fr} ({self.get_media_type_display()})"

class PastPresident(models.Model):
    """Modèle pour les anciens présidents (et le président actuel) de l'association"""
    name = models.CharField(max_length=200, verbose_name="Nom et Prénom")
    mandate_start = models.PositiveIntegerField(verbose_name="Année de début de mandat", help_text="Ex: 2018")
    mandate_end = models.PositiveIntegerField(verbose_name="Année de fin de mandat", help_text="Ex: 2019", blank=True, null=True)
    current_function = models.CharField(max_length=200, verbose_name="Fonction actuelle", blank=True, null=True, help_text="Ex: Ingénieur Logiciel chez Google")
    bio = RichTextField(verbose_name="Biographie / Mot du Président")
    photo = models.ImageField(upload_to='presidents/', verbose_name="Photo de Profil")
    is_current = models.BooleanField(default=False, verbose_name="Est le président actuel ?")
    
    facebook_link = models.URLField(blank=True, null=True, verbose_name="Lien Facebook")
    linkedin_link = models.URLField(blank=True, null=True, verbose_name="Lien LinkedIn")
    twitter_link = models.URLField(blank=True, null=True, verbose_name="Lien Twitter/X")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Président"
        verbose_name_plural = "Présidents"
        ordering = ['-mandate_start']

    def __str__(self):
        mandate = f"{self.mandate_start}"
        if self.mandate_end:
            mandate += f" - {self.mandate_end}"
        else:
            mandate += " - Présent"
        
        status = " (Actuel)" if self.is_current else ""
        return f"{self.name} | {mandate}{status}"

class Contact(models.Model):
    """Modèle pour les messages de contact"""
    nom_prenom = models.CharField(max_length=200, verbose_name="Nom et Prénom")
    email = models.EmailField(verbose_name="Adresse e-mail")
    telephone = models.CharField(max_length=20, blank=True, verbose_name="Numéro de téléphone")
    sujet = models.CharField(max_length=200, verbose_name="Sujet")
    message = models.TextField(verbose_name="Message")
    is_read = models.BooleanField(default=False, verbose_name="Lu")
    is_replied = models.BooleanField(default=False, verbose_name="Répondu")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Message de contact"
        verbose_name_plural = "Messages de contact"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.nom_prenom} - {self.sujet}"

class SiteSettings(models.Model):
    """Paramètres du site"""
    site_name = models.CharField(max_length=200, default="COMS.A.S")
    slogan_fr = models.CharField(max_length=300, verbose_name="Slogan (Français)")
    slogan_en = models.CharField(max_length=300, verbose_name="Slogan (Anglais)")
    description_fr = RichTextField(verbose_name="Description de l'association (Français)")
    description_en = RichTextField(verbose_name="Description de l'association (Anglais)")
    president_message_fr = RichTextField(verbose_name="Message du président (Français)")
    president_message_en = RichTextField(verbose_name="Message du président (Anglais)")
    logo = models.ImageField(upload_to='site/', blank=True, null=True)
    hero_image = models.ImageField(upload_to='site/', blank=True, null=True)
    facebook_url = models.URLField(blank=True)
    whatsapp_group_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    
    class Meta:
        verbose_name = "Paramètres du site"
        verbose_name_plural = "Paramètres du site"
    
    def __str__(self):
        return self.site_name

# ------------- PROJECT SUBMISSION SYSTEM -------------

class ProjectSubmission(models.Model):
    """Soumission de projet par un visiteur"""
    STATUS_CHOICES = [
        ('idea', 'Idée'),
        ('prototype', 'Prototype'),
        ('final', 'Finalisé'),
        ('market', 'Déjà sur le marché'),
    ]
    
    project_name = models.CharField(max_length=200, verbose_name="Nom du projet")
    description = models.TextField(verbose_name="Description du projet")
    domain = models.CharField(max_length=100, verbose_name="Domaine / Secteur")
    presentation_time = models.CharField(max_length=100, verbose_name="Heure de disponibilité pour présentation")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='idea', verbose_name="État d'avancement")
    additional_info = models.TextField(blank=True, null=True, verbose_name="Informations complémentaires")
    
    submitter_name = models.CharField(max_length=200, verbose_name="Nom du porteur")
    submitter_email = models.EmailField(verbose_name="Email de contact")
    submitter_tel = models.CharField(max_length=20, verbose_name="Téléphone")
    logo = models.ImageField(upload_to='projects/logos/', blank=True, null=True, verbose_name="Logo du projet")
    
    is_reviewed = models.BooleanField(default=False, verbose_name="Revu par l'admin")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Soumission de Projet"
        verbose_name_plural = "Soumissions de Projets"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.project_name} - {self.submitter_name}"

# ------------- CLUB COMMISSIONS (DIRECTIONS) -------------

class ClubCommission(models.Model):
    """Commissions permanentes du Club COMS.A.S"""
    name = models.CharField(max_length=255, verbose_name="Nom de la commission")
    slug = models.SlugField(max_length=255, unique=True, verbose_name="Slug")
    description = models.TextField(verbose_name="Description", blank=True)
    role = models.TextField(verbose_name="Rôle et Missions", blank=True, help_text="Rôle, attributions et objectifs de la commission")
    icon = models.CharField(max_length=255, default='fas fa-users-cog', verbose_name="Icône FontAwesome")
    
    # Responsables directs (optionnels si désignés hors candidatures)
    supervisor_name = models.CharField(max_length=200, blank=True, verbose_name="Superviseur")
    director_name = models.CharField(max_length=200, blank=True, verbose_name="Directeur")
    deputy_director_name = models.CharField(max_length=200, blank=True, verbose_name="Directeur Adjoint")
    rapporteur_name = models.CharField(max_length=200, blank=True, verbose_name="Rapporteur")
    
    class Meta:
        verbose_name = "Commission du Club"
        verbose_name_plural = "Commissions du Club"
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def approved_applications(self):
        return self.applications.filter(status='approved')

    @property
    def get_director(self):
        app = self.applications.filter(status='approved', role_applied='director').first()
        if app:
            return app
        if self.director_name:
            return {'nom_prenom': self.director_name, 'role_title': 'Directeur', 'is_custom': True}
        return None

    @property
    def get_deputy_director(self):
        app = self.applications.filter(status='approved', role_applied='deputy_director').first()
        if app:
            return app
        if self.deputy_director_name:
            return {'nom_prenom': self.deputy_director_name, 'role_title': 'Directeur Adjoint', 'is_custom': True}
        return None

    @property
    def get_rapporteur(self):
        app = self.applications.filter(status='approved', role_applied__in=['rapporteur', 'deputy_rapporteur']).first()
        if app:
            return app
        if self.rapporteur_name:
            return {'nom_prenom': self.rapporteur_name, 'role_title': 'Rapporteur', 'is_custom': True}
        return None

    @property
    def get_supervisor(self):
        app = self.applications.filter(status='approved', role_applied='supervisor').first()
        if app:
            return app
        if self.supervisor_name:
            return {'nom_prenom': self.supervisor_name, 'role_title': 'Superviseur', 'is_custom': True}
        return None

    @property
    def get_members(self):
        return self.applications.filter(status='approved', role_applied='member').order_by('nom_prenom')

class ClubCommissionApplication(models.Model):
    """Candidature à une commission du Club"""
    STATUT_CHOICES = [
        ('pending', 'En attente'),
        ('approved', 'Approuvé'),
        ('rejected', 'Rejeté'),
    ]
    ROLE_CHOICES = [
        ('director', 'Directeur'),
        ('deputy_director', 'Directeur Adjoint'),
        ('rapporteur', 'Rapporteur'),
        ('deputy_rapporteur', 'Rapporteur Adjoint'),
        ('supervisor', 'Superviseur'),
        ('member', 'Membre'),
    ]
    
    commission = models.ForeignKey(ClubCommission, on_delete=models.CASCADE, related_name='applications', verbose_name="Commission")
    nom_prenom = models.CharField(max_length=200, verbose_name="Nom et Prénom")
    email = models.EmailField(verbose_name="Adresse e-mail")
    telephone = models.CharField(max_length=20, verbose_name="Numéro de téléphone")
    niveau = models.CharField(max_length=50, verbose_name="Niveau d'étude")
    photo = models.ImageField(upload_to='club/applications/', verbose_name="Photo portrait", blank=True, null=True)
    motivation = models.TextField(verbose_name="Motivation")
    role_applied = models.CharField(max_length=30, choices=ROLE_CHOICES, default='member', verbose_name="Poste souhaité")
    
    status = models.CharField(max_length=20, choices=STATUT_CHOICES, default='pending', verbose_name="Statut")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Candidature Commission Club"
        verbose_name_plural = "Candidatures Commissions Club"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.nom_prenom} -> {self.commission.name}"

    @property
    def member_profile_url(self):
        from main.models import Member
        m = Member.objects.filter(email=self.email).first()
        if not m:
            m = Member.objects.filter(nom_prenom__iexact=self.nom_prenom).first()
        if m:
            if m.portfolio_enabled and m.portfolio_slug:
                return reverse('member_portfolio', kwargs={'slug': m.portfolio_slug})
            return reverse('member_profile', kwargs={'pk': m.pk})
        return None

# ------------- SPONSORSHIP SYSTEM -------------

class SponsorshipSession(models.Model):
    """Session de parrainage (ex: '2025-2')"""
    name = models.CharField(max_length=100, verbose_name="Nom de la session")
    start_date = models.DateField(verbose_name="Date de début")
    end_date = models.DateField(verbose_name="Date de fin")
    is_active = models.BooleanField(default=True, verbose_name="Session active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Session de Parrainage"
        verbose_name_plural = "Sessions de Parrainage"
        ordering = ['-start_date']

    def __str__(self):
        return self.name

class Mentor(models.Model):
    """Parrain (Senior Student ou Professionnel)"""
    LEVEL_CHOICES = [
        ('L2', 'Licence 2 Informatique (Co-parrain)'),
        ('ICT-L2', 'ICT4D - Licence 2 (Co-parrain)'),
        ('L3', 'Licence 3 Informatique'),
        ('ICT-L3', 'ICT4D - Licence 3'),
        ('MIS', 'Master Informatique Spécialisé (MIS)'),
        ('M1', 'Master 1 Informatique'),
        ('M2', 'Master 2 Informatique'),
        ('PHD', 'Doctorat / PhD'),
        ('ALUMNI', 'Alumni / Professionnel en poste'),
    ]
    ROLE_CHOICES = [
        ('parrain', 'Parrain (L3, Master, Doctorat, Professionnel)'),
        ('co_parrain', 'Co-parrain (Licence 2 / ICT-L2)'),
    ]
    CYCLE_CHOICES = [
        ('licence', 'Licence (L2, L3)'),
        ('mis', 'Master Informatique Spécialisé (MIS)'),
        ('master', 'Master Recherche (M1, M2)'),
        ('doctorat', 'Doctorat (PhD)'),
        ('professionnel', 'Professionnel / Entreprise / Alumni'),
    ]
    SPECIALTY_CHOICES = [
        ('DS', 'Data Science & Intelligence Artificielle'),
        ('RESEAU', 'Réseau, Systèmes & Cloud'),
        ('SECU', 'Sécurité Informatique & Cyber'),
        ('GL', 'Génie Logiciel & Développement Web/Mobile'),
    ]
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'En attente de paiement'),
        ('initiated', 'Paiement initié'),
        ('confirmed', 'Paiement confirmé'),
        ('pay_later', 'À régler plus tard (Auprès du comité)'),
        ('failed', 'Paiement échoué'),
        ('cancelled', 'Paiement annulé'),
    ]

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    session = models.ForeignKey(SponsorshipSession, on_delete=models.CASCADE, verbose_name="Session")
    first_name = models.CharField(max_length=100, verbose_name="Prénom")
    last_name = models.CharField(max_length=100, verbose_name="Nom")
    phone = models.CharField(max_length=30, verbose_name="Téléphone")
    email = models.EmailField(verbose_name="Email")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='parrain', verbose_name="Rôle (Parrain / Co-parrain)")
    cycle = models.CharField(max_length=50, choices=CYCLE_CHOICES, default='professionnel', verbose_name="Cycle d'études ou statut")
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, verbose_name="Niveau")
    filiere_option = models.CharField(max_length=500, blank=True, default="", verbose_name="Filière ou Option")
    
    # Données professionnelles & Portrait obligatoire
    photo = models.ImageField(upload_to='sponsorship/mentors/', verbose_name="Photo Portrait Officielle", blank=True, null=True)
    profession = models.CharField(max_length=500, blank=True, default="", verbose_name="Profession / Intitulé du poste")
    company = models.CharField(max_length=500, blank=True, default="", verbose_name="Entreprise / Organisation")
    years_of_experience = models.PositiveIntegerField(default=1, verbose_name="Années d'expérience professionnelle")
    bio = models.TextField(blank=True, default="", verbose_name="Courte biographie / Présentation")
    
    specialty = models.CharField(max_length=20, choices=SPECIALTY_CHOICES, verbose_name="Spécialité")
    expertise_domains = models.TextField(verbose_name="Compétences & Domaines d'expertise (séparés par des virgules)")
    skills_with_levels = models.JSONField(default=list, blank=True, verbose_name="Compétences détaillées avec niveau")
    max_mentees = models.IntegerField(default=2, verbose_name="Nombre max de filleuls")
    status = models.CharField(max_length=20, default='pending', choices=[('pending', 'En attente'), ('approved', 'Validé'), ('rejected', 'Refusé')], verbose_name="Statut")
    
    # Paiement & Pass Soirée
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=5000, verbose_name="Tarif d'inscription (FCFA)")
    is_paid = models.BooleanField(default=False, verbose_name="Paiement validé")
    pay_later = models.BooleanField(default=False, verbose_name="Payer plus tard (Règlement auprès du comité)")
    payment_status = models.CharField(max_length=20, default='pending', choices=PAYMENT_STATUS_CHOICES, verbose_name="Statut du paiement")
    transaction_id = models.CharField(max_length=100, blank=True, null=True, unique=True, verbose_name="ID Unique de Transaction")
    payment_reference = models.CharField(max_length=150, blank=True, default="", verbose_name="Référence passerelle Mobile Money")
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name="Date de paiement")
    ticket_pdf = models.FileField(upload_to='sponsorship/passes/', blank=True, null=True, verbose_name="Pass Soirée Officiel (PDF)")
    qr_code = models.ImageField(upload_to='sponsorship/qrcodes/', blank=True, null=True, verbose_name="Code QR Pass")
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Parrain"
        verbose_name_plural = "Parrains"

    def __str__(self):
        title = f"{self.profession} chez {self.company}" if self.profession else self.get_specialty_display()
        return f"{self.first_name} {self.last_name} ({title})"
    
    @property
    def current_mentees_count(self):
        return self.mentee_set.count()

# Constants for Sponsorship
COMPETENCIES_LIST = [
    ('python', 'Python'), ('java', 'Java'), ('c_cpp', 'C/C++'), ('javascript', 'JavaScript'),
    ('html_css', 'HTML/CSS'), ('react', 'React/Next.js'), ('flutter', 'Flutter'),
    ('sql', 'SQL/Database'), ('git', 'Git/GitHub'), ('docker', 'Docker'),
    ('ui_ux', 'UI/UX Design'), ('graphic_design', 'Design Graphique'),
    ('communication', 'Communication'), ('project_management', 'Gestion de Projet'),
]

DOMAINS_LIST = [
    ('software_eng', 'Génie Logiciel'), 
    ('data_science', 'Data Science / AI'), 
    ('cybersecurity', 'Cybersécurité'),
    ('cloud_devops', 'Cloud & DevOps'),
    ('network_admin', 'Administration Réseaux'),
    ('mobile_dev', 'Développement Mobile'),
    ('web_dev', 'Développement Web'),
    ('product_management', 'Product Management'),
    ('research', 'Recherche Académique'),
    ('consulting', 'Consulting / Audit'),
]

class Mentee(models.Model):
    """Filleul (Junior Student)"""
    LEVEL_CHOICES = [
        ('L1', 'Licence 1 Informatique'),
        ('L2', 'Licence 2 Informatique'),
        ('L3', 'Licence 3 Informatique'),
        ('ICT-L1', 'ICT4D - Licence 1'),
        ('ICT-L2', 'ICT4D - Licence 2'),
        ('ICT-L3', 'ICT4D - Licence 3'),
        ('MIS', 'Master Informatique Spécialisé (MIS)'),
        ('M1', 'Master 1 Informatique'),
        ('M2', 'Master 2 Informatique'),
        ('PhD', 'Doctorat / PhD'),
    ]
    CYCLE_CHOICES = [
        ('licence', 'Licence (L1, L2, L3)'),
        ('mis', 'Master Informatique Spécialisé (MIS)'),
        ('master', 'Master Recherche (M1, M2)'),
        ('doctorat', 'Doctorat (PhD)'),
    ]
    SPECIALTY_CHOICES = [
        ('DS', 'Data Science & Intelligence Artificielle'),
        ('RESEAU', 'Réseau, Systèmes & Cloud'),
        ('SECU', 'Sécurité Informatique & Cyber'),
        ('GL', 'Génie Logiciel & Développement Web/Mobile'),
    ]
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('paid', 'Payé & En attente d\'affectation'),
        ('matched', 'Binôme assigné'),
        ('waiting_list', 'Liste d\'attente'),
        ('rejected', 'Refusé'),
        ('cancelled', 'Annulé'),
    ]
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'En attente de paiement'),
        ('initiated', 'Paiement initié'),
        ('confirmed', 'Paiement confirmé'),
        ('pay_later', 'À régler plus tard (Auprès du comité)'),
        ('failed', 'Paiement échoué'),
        ('cancelled', 'Paiement annulé'),
    ]
    
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    session = models.ForeignKey(SponsorshipSession, on_delete=models.CASCADE, verbose_name="Session", null=True)
    first_name = models.CharField(max_length=100, verbose_name="Prénom")
    last_name = models.CharField(max_length=100, verbose_name="Nom")
    phone = models.CharField(max_length=30, verbose_name="Téléphone")
    email = models.EmailField(verbose_name="Adresse e-mail")
    cycle = models.CharField(max_length=50, choices=CYCLE_CHOICES, default='licence', verbose_name="Cycle d'études")
    level = models.CharField(max_length=50, choices=LEVEL_CHOICES, verbose_name="Niveau d'étude")
    filiere_option = models.CharField(max_length=500, blank=True, default="", verbose_name="Filière ou Option")
    
    # Données professionnelles & Portrait obligatoire
    photo = models.ImageField(upload_to='sponsorship/mentees/', verbose_name="Photo Portrait Officielle", blank=True, null=True)
    desired_specialty = models.CharField(max_length=500, verbose_name="Spécialité visée")
    competencies = models.TextField(verbose_name="Compétences actuelles (Liste)")
    skills_to_acquire = models.TextField(verbose_name="Compétences ciblées / à acquérir", blank=True, default="")
    desired_mentor_type = models.TextField(blank=True, default="", verbose_name="Description du type de parrain souhaité")
    professional_domains = models.TextField(verbose_name="Domaines professionnels souhaités", default="")
    bio = models.TextField(blank=True, default="", verbose_name="Présentation / Motivations")
    status = models.CharField(max_length=20, default='pending', choices=STATUS_CHOICES, verbose_name="Statut")
    
    # Paiement & Pass Soirée
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=5000, verbose_name="Tarif d'inscription (FCFA)")
    is_paid = models.BooleanField(default=False, verbose_name="Paiement validé")
    pay_later = models.BooleanField(default=False, verbose_name="Payer plus tard (Règlement auprès du comité)")
    payment_status = models.CharField(max_length=20, default='pending', choices=PAYMENT_STATUS_CHOICES, verbose_name="Statut du paiement")
    transaction_id = models.CharField(max_length=100, blank=True, null=True, unique=True, verbose_name="ID Unique de Transaction")
    payment_reference = models.CharField(max_length=150, blank=True, default="", verbose_name="Référence passerelle Mobile Money")
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name="Date de paiement")
    ticket_pdf = models.FileField(upload_to='sponsorship/passes/', blank=True, null=True, verbose_name="Pass Soirée Officiel (PDF)")
    qr_code = models.ImageField(upload_to='sponsorship/qrcodes/', blank=True, null=True, verbose_name="Code QR Pass")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Filleul"
        verbose_name_plural = "Filleuls"

    def __str__(self):
        return f"{self.first_name} {self.last_name} (Vise: {self.desired_specialty})"

class Match(models.Model):
    """Binôme (Pairing)"""
    session = models.ForeignKey(SponsorshipSession, on_delete=models.CASCADE, verbose_name="Session")
    mentor = models.ForeignKey(Mentor, on_delete=models.CASCADE, verbose_name="Parrain")
    mentee = models.OneToOneField(Mentee, on_delete=models.CASCADE, verbose_name="Filleul")
    compatibility_score = models.FloatField(default=0.0, verbose_name="Score de compatibilité (0 à 100)")
    match_notes = models.TextField(blank=True, default="", verbose_name="Notes d'affectation")
    is_confirmed_by_admin = models.BooleanField(default=True, verbose_name="Confirmé par l'administration")
    notified_at = models.DateTimeField(null=True, blank=True, verbose_name="Date de notification")
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, verbose_name="Actif")
    
    class Meta:
        verbose_name = "Binôme"
        verbose_name_plural = "Binômes"
        ordering = ['-created_at']
        unique_together = ['mentor', 'mentee']
    
    def __str__(self):
        return f"{self.mentor} - {self.mentee} (Score: {self.compatibility_score}%)"

class Contest(models.Model):
    """Concours / Élection"""
    title = models.CharField(max_length=200, verbose_name="Titre du concours")
    slug = models.SlugField(unique=True, help_text="URL conviviale (ex: miss-master-2026)")
    description = models.TextField(verbose_name="Description")
    image = models.ImageField(upload_to='contests/', blank=True, null=True, verbose_name="Image de couverture")
    
    start_date = models.DateTimeField(verbose_name="Date de début")
    end_date = models.DateTimeField(verbose_name="Date de fin")
    is_active = models.BooleanField(default=True, verbose_name="Actif")
    allow_public_candidates = models.BooleanField(default=False, verbose_name="Autoriser les candidatures publiques")
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Concours"
        verbose_name_plural = "Concours"
        ordering = ['-start_date']

    def __str__(self):
        return self.title
        
    def is_open(self):
        from django.utils import timezone
        now = timezone.now()
        return self.is_active and self.start_date <= now <= self.end_date

class Candidate(models.Model):
    """Candidat à un concours"""
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('approved', 'Approuvé'),
        ('rejected', 'Rejeté'),
    ]
    
    contest = models.ForeignKey(Contest, on_delete=models.CASCADE, related_name='candidates', verbose_name="Concours")
    name = models.CharField(max_length=200, verbose_name="Nom du candidat / Projet")
    description = models.TextField(verbose_name="Bio / Description")
    image = models.ImageField(upload_to='candidates/', verbose_name="Photo / Image")
    video_url = models.URLField(blank=True, null=True, verbose_name="Lien Vidéo (YouTube etc.)")
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='approved', verbose_name="Statut")
    
    # New fields for Miss/Mister
    age = models.PositiveIntegerField(null=True, blank=True, verbose_name="Âge")
    level = models.CharField(max_length=50, blank=True, verbose_name="Niveau d'étude")
    school = models.CharField(max_length=200, blank=True, verbose_name="Établissement")
    candidate_type = models.CharField(max_length=20, choices=[('miss', 'Miss'), ('mister', 'Mister')], null=True, blank=True, verbose_name="Type de candidat")
    phone = models.CharField(max_length=20, blank=True, null=True, verbose_name="Téléphone")
    
    votes_count = models.IntegerField(default=0, verbose_name="Nombre de votes") # Denormalized for performance
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Revenus générés (FCFA)")
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Candidat"
        verbose_name_plural = "Candidats"
        ordering = ['-votes_count', 'name']

    def __str__(self):
        return f"{self.name} ({self.contest.title})"

class CandidateImage(models.Model):
    """Images supplémentaires pour la galerie d'un candidat"""
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='gallery', verbose_name="Candidat")
    image = models.ImageField(upload_to='candidates/gallery/', verbose_name="Image")
    order = models.PositiveIntegerField(default=0, verbose_name="Ordre")
    
    class Meta:
        verbose_name = "Image Galerie Candidat"
        verbose_name_plural = "Images Galerie Candidat"
        ordering = ['order']

class Vote(models.Model):
    """Vote individuel ou multiple (payant)"""
    VOTE_STATUS = [
        ('pending', 'En attente'),
        ('processing', 'En cours'),
        ('completed', 'Confirmé'),
        ('failed', 'Échoué'),
        ('cancelled', 'Annulé'),
    ]

    contest = models.ForeignKey(Contest, on_delete=models.CASCADE, verbose_name="Concours")
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, verbose_name="Candidat")
    
    # Voter info
    voter_email = models.EmailField(verbose_name="Email Votant", default="", blank=True)
    voter_matricule = models.CharField(max_length=20, verbose_name="Matricule Votant", default="", blank=True)
    voter_phone = models.CharField(max_length=20, verbose_name="Téléphone Votant", default="")
    operator = models.CharField(max_length=20, blank=True, null=True, verbose_name="Opérateur")
    voter_name = models.CharField(max_length=200, blank=True, null=True, verbose_name="Nom du Votant")
    voter_school = models.CharField(max_length=200, blank=True, null=True, verbose_name="Établissement du Votant")
    is_anonymous = models.BooleanField(default=False, verbose_name="Vote Anonyme")
    
    # Payment info
    vote_count = models.IntegerField(default=1, verbose_name="Nombre de voix")
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Montant payé (FCFA)")
    transaction_id = models.CharField(max_length=100, unique=True, null=True, blank=True, verbose_name="ID Transaction")
    payment_reference = models.CharField(max_length=100, blank=True, null=True, verbose_name="Référence Paiement")
    withdrawal_reference = models.CharField(max_length=100, blank=True, null=True, verbose_name="Référence Retrait")
    status = models.CharField(max_length=20, choices=VOTE_STATUS, default='pending', verbose_name="Statut")
    
    # Audit info
    ip_address = models.GenericIPAddressField(verbose_name="Adresse IP", null=True, blank=True)
    session_key = models.CharField(max_length=40, blank=True, null=True, verbose_name="Clé de session")
    user_agent = models.TextField(blank=True, null=True, verbose_name="User Agent")
    
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True, verbose_name="Date de confirmation")

    class Meta:
        verbose_name = "Vote"
        verbose_name_plural = "Votes"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['contest', 'ip_address', 'session_key']),
            models.Index(fields=['transaction_id']),
            models.Index(fields=['payment_reference']),
        ]

    def __str__(self):
        return f"Vote pour {self.candidate} par {self.ip_address}"

# =============================================================================
# NOUVELLES FONCTIONNALITÉS (REQ 2026-02-12)
# =============================================================================

class RequestDocument(models.Model):
    """Modèle de requête (PDF, Word, Image)"""
    DOC_TYPES = [
        ('pdf', 'PDF'),
        ('word', 'Word'),
        ('image', 'Image'),
        ('text', 'Texte'),
    ]
    
    title = models.CharField(max_length=200, verbose_name="Titre du modèle")
    description = models.TextField(verbose_name="Description / Instructions", blank=True)
    file = models.FileField(upload_to='requests/documents/', blank=True, null=True, verbose_name="Fichier (PDF, Docx...)")
    image_preview = models.ImageField(upload_to='requests/previews/', blank=True, null=True, verbose_name="Aperçu (Image)")
    doc_type = models.CharField(max_length=10, choices=DOC_TYPES, default='pdf', verbose_name="Type de fichier")
    
    downloads_count = models.IntegerField(default=0, verbose_name="Nombre de téléchargements")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Modèle de Requête"
        verbose_name_plural = "Modèles de Requêtes"
        ordering = ['title']

    def __str__(self):
        return self.title

class Professor(models.Model):
    """Enseignant du département"""
    GRADES = [
        ('Pr', 'Professeur Titulaire'),
        ('Mc', 'Maître de Conférences'),
        ('Dr', 'Chargé de cours'),
        ('Ass', 'Assistant'),
        ('Mon', 'Moniteur'),
    ]
    
    name = models.CharField(max_length=200, verbose_name="Nom complet")
    grade = models.CharField(max_length=10, choices=GRADES, verbose_name="Grade", blank=True)
    specialty = models.CharField(max_length=200, verbose_name="Spécialité", blank=True)
    
    office_description = RichTextField(verbose_name="Description/Localisation du Bureau", blank=True)
    office_photo = models.ImageField(upload_to='department/offices/', blank=True, null=True, verbose_name="Photo de la porte du bureau")
    profile_photo = models.ImageField(upload_to='department/professors/', blank=True, null=True, verbose_name="Photo de profil")
    
    email = models.EmailField(blank=True, verbose_name="Email professionnel")
    is_active = models.BooleanField(default=True)
    
    class Meta:
        verbose_name = "Enseignant"
        verbose_name_plural = "Enseignants"
        ordering = ['name']

    def __str__(self):
        return f"{self.grade} {self.name}"

class Classroom(models.Model):
    """Salle de cours / Laboratoire"""
    name = models.CharField(max_length=100, verbose_name="Nom de la salle (ex: S001)")
    capacity = models.IntegerField(verbose_name="Capacité (places)", blank=True, null=True)
    location_description = RichTextField(verbose_name="Description / Localisation")
    photo = models.ImageField(upload_to='department/classrooms/', blank=True, null=True, verbose_name="Photo de la salle")
    is_lab = models.BooleanField(default=False, verbose_name="Est un laboratoire")
    
    class Meta:
        verbose_name = "Salle de cours"
        verbose_name_plural = "Salles de cours"
        ordering = ['name']

    def __str__(self):
        return self.name

class Delegate(models.Model):
    """Délégué de classe"""
    LEVEL_CHOICES = [
        ('L1', 'Licence 1'),
        ('L2', 'Licence 2'),
        ('L3', 'Licence 3'),
        ('M1', 'Master 1'),
        ('M2', 'Master 2'),
        ('ICT-L1', 'ICT-L1'),
        ('ICT-L2', 'ICT-L2'),
        ('ICT-L3', 'ICT-L3'),
    ]
    
    name = models.CharField(max_length=200, verbose_name="Nom complet")
    slug = models.SlugField(unique=True, blank=True, null=True, verbose_name="Slug")
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, verbose_name="Niveau")
    photo = models.ImageField(upload_to='department/delegates/', blank=True, null=True, verbose_name="Photo")
    phone = models.CharField(max_length=20, verbose_name="Téléphone (WhatsApp)")
    email = models.EmailField(blank=True, verbose_name="Email")
    year = models.CharField(max_length=9, verbose_name="Année académique (ex: 2025-2026)", default="2025-2026")
    motto = models.CharField(max_length=200, blank=True, verbose_name="Devise / Citation")
    bio = models.TextField(blank=True, null=True, verbose_name="Biographie / Message")
    
    # Social links
    linkedin_url = models.URLField(blank=True, null=True, verbose_name="Lien LinkedIn")
    github_url = models.URLField(blank=True, null=True, verbose_name="Lien GitHub")
    facebook_url = models.URLField(blank=True, null=True, verbose_name="Lien Facebook")
    
    class Meta:
        verbose_name = "Délégué"
        verbose_name_plural = "Délégués"
        ordering = ['level', 'name']

    def __str__(self):
        return f"{self.name} ({self.level})"

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            self.slug = slugify(self.name)
            # Basic uniqueness check
            original_slug = self.slug
            counter = 1
            while Delegate.objects.filter(slug=self.slug).exists():
                self.slug = f"{original_slug}-{counter}"
                counter += 1
        super().save(*args, **kwargs)

class BlogArticle(models.Model):
    """Article de blog (Conseils, Tutos...)"""
    CATEGORIES = [
        ('tuto', 'Tutoriel'),
        ('conseil', 'Conseil Académique'),
        ('stage', 'Stage & Emploi'),
        ('master', 'Master & Recherche'),
        ('vie', 'Vie Associative'),
    ]
    
    title = models.CharField(max_length=200, verbose_name="Titre")
    slug = models.SlugField(unique=True, help_text="URL conviviale")
    image = models.ImageField(upload_to='blog/', blank=True, null=True, verbose_name="Image de couverture")
    content = RichTextField(verbose_name="Contenu de l'article")
    category = models.CharField(max_length=20, choices=CATEGORIES, default='conseil', verbose_name="Catégorie")
    
    author = models.ForeignKey(Member, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Auteur")
    published_at = models.DateTimeField(verbose_name="Date de publication", default=timezone.now)
    is_published = models.BooleanField(default=False, verbose_name="Publié")
    
    views_count = models.IntegerField(default=0, verbose_name="Vues")
    likes_count = models.IntegerField(default=0, verbose_name="J'aime")
    
    class Meta:
        verbose_name = "Article de Blog"
        verbose_name_plural = "Articles de Blog"
        ordering = ['-published_at']

    def __str__(self):
        return self.title

class Archive(models.Model):
    """Modèle pour les archives (PV, documents, images)"""
    
    LEVEL_CHOICES = [
        ('L1', 'Licence 1'),
        ('L2', 'Licence 2'),
        ('L3', 'Licence 3'),
        ('M1', 'Master 1'),
        ('M2', 'Master 2'),
        ('ICT-L1', 'ICT-L1'),
        ('ICT-L2', 'ICT-L2'),
        ('ICT-L3', 'ICT-L3'),
        ('OTHER', 'Autre'),
    ]
    
    CATEGORY_CHOICES = [
        ('PV', 'Procès Verbal'),
        ('OTHER', 'Autre Document'),
    ]
    
    title = models.CharField(max_length=200, verbose_name="Titre du document")
    slug = models.SlugField(unique=True, blank=True, null=True, verbose_name="Slug URL")
    description = models.TextField(blank=True, verbose_name="Description optionnelle")
    file = models.FileField(upload_to='archives/%Y/%m/', verbose_name="Fichier (PDF, Image...)")
    academic_year = models.CharField(max_length=9, default="2023-2024", verbose_name="Année Académique", help_text="Ex: 2023-2024")
    level = models.CharField(max_length=10, choices=LEVEL_CHOICES, verbose_name="Niveau d'étude")
    category = models.CharField(max_length=10, choices=CATEGORY_CHOICES, default='PV', verbose_name="Catégorie")
    
    # Engagement stats
    views_count = models.IntegerField(default=0, verbose_name="Vues")
    downloads_count = models.IntegerField(default=0, verbose_name="Téléchargements")
    likes_count = models.IntegerField(default=0, verbose_name="Likes")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date d'ajout")
    
    class Meta:
        verbose_name = "Archive"
        verbose_name_plural = "Archives"
        ordering = ['-academic_year', '-created_at']
        
    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            base_slug = slugify(self.title)
            # Ensure unique slug
            unique_slug = base_slug
            counter = 1
            while Archive.objects.filter(slug=unique_slug).exists(): # Note: this check works on create, but might need exclusion for update if not careful. slug usually set once.
                unique_slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = unique_slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.academic_year})"

    @property
    def is_image(self):
        if not self.file: return False
        try:
            ext = self.file.name.lower().split('.')[-1]
            return ext in ['jpg', 'jpeg', 'png', 'gif', 'webp']
        except: return False

    @property
    def is_pdf(self):
        if not self.file: return False
        try:
            return self.file.name.lower().endswith('.pdf')
        except: return False

class ArchiveComment(models.Model):
    """Commentaires sur les archives"""
    archive = models.ForeignKey(Archive, on_delete=models.CASCADE, related_name='comments', verbose_name="Archive")
    author_name = models.CharField(max_length=100, verbose_name="Nom complet", default="Anonyme")
    content = models.TextField(verbose_name="Commentaire")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date")
    
    class Meta:
        verbose_name = "Commentaire Archive"
        verbose_name_plural = "Commentaires Archives"
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Com de {self.author_name} sur {self.archive.title}"


# =============================================================================
# J.U.IN 2026, JOURNÉES UNIVERSITAIRES DE L'INFORMATIQUE
# =============================================================================

SCHOOL_CHOICES = [
    ('UY1', 'Université de Yaoundé I, Faculté des Sciences'),
    ('ENSPY', 'École Nationale Supérieure Polytechnique de Yaoundé'),
    ('STJEAN', 'Institut Saint-Jean'),
    ('SUPPTIC', "SUP'PTIC"),
    ('EBOLOWA', "Université d'Ebolowa"),
    ('OTHER', 'Autre'),
]

class JUINEdition(models.Model):
    """Édition du J.U.IN"""

    edition_number = models.PositiveIntegerField(verbose_name="Numéro d'édition", default=20)
    title = models.CharField(max_length=300, verbose_name="Titre de l'édition")
    theme = models.CharField(max_length=500, verbose_name="Thème")
    slogan = models.CharField(max_length=200, default="Coder • Innover • Entreprendre", verbose_name="Slogan")
    description = models.TextField(verbose_name="Description / Argumentaire scientifique")
    start_date = models.DateField(verbose_name="Date de début")
    end_date = models.DateField(verbose_name="Date de fin")
    location = models.CharField(max_length=300, verbose_name="Lieu", default="Campus UY1, Esplanade extension 1")
    cover_image = models.ImageField(upload_to='juin/covers/', blank=True, null=True, verbose_name="Image de couverture")
    is_active = models.BooleanField(default=True, verbose_name="Édition active (courante)")
    applications_open = models.BooleanField(default=True, verbose_name="Inscriptions aux commissions ouvertes")
    donations_open = models.BooleanField(default=True, verbose_name="Dons ouverts")
    president_name = models.CharField(max_length=200, default="MFENJOU ANAS CHERIF", verbose_name="Président du comité")
    president_contact = models.CharField(max_length=50, blank=True, verbose_name="Contact président")
    
    # Miss & Mister Contest Controls
    contest_registration_open = models.BooleanField(default=True, verbose_name="Inscriptions Miss/Mister ouvertes")
    contest_voting_active = models.BooleanField(default=True, verbose_name="Votes Miss/Mister actifs")
    contest_results_published = models.BooleanField(default=False, verbose_name="Publier les résultats finaux")
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Édition J.U.IN"
        verbose_name_plural = "Éditions J.U.IN"
        ordering = ['-edition_number']

    def __str__(self):
        return f"J.U.IN {self.edition_number}ème, {self.title}"


class JUINCommission(models.Model):
    """Commission du J.U.IN"""
    ICON_CHOICES = [
        ('fa-bullhorn', 'Communication'),
        ('fa-microphone', 'Conférences'),
        ('fa-laptop-code', 'Projets & Innovations'),
        ('fa-handshake', 'Partenariats'),
        ('fa-paint-brush', 'Design & Infographie'),
        ('fa-truck', 'Logistique'),
        ('fa-shield-alt', 'Protocole'),
        ('fa-utensils', 'Gastronomie'),
        ('fa-music', 'Animation & Divertissement'),
        ('fa-glass-cheers', 'Soirée de Gala'),
    ]

    edition = models.ForeignKey(JUINEdition, on_delete=models.CASCADE, related_name='commissions', verbose_name="Édition")
    name = models.CharField(max_length=200, verbose_name="Nom de la commission")
    slug = models.SlugField(unique=True, blank=True, null=True, verbose_name="Slug")
    code = models.CharField(max_length=30, verbose_name="Code (ex: CELLCOM-JUIN)")
    description = models.TextField(verbose_name="Description / Mission")
    icon = models.CharField(max_length=50, choices=ICON_CHOICES, default='fa-bullhorn', verbose_name="Icône FontAwesome")
    color = models.CharField(max_length=20, default='primary', verbose_name="Couleur Bootstrap (primary, success…)")
    chef_nom = models.CharField(max_length=200, blank=True, verbose_name="Nom du/de la Chef·fe")
    chef_contact = models.CharField(max_length=100, blank=True, verbose_name="Contact Chef·fe")
    order = models.PositiveIntegerField(default=0, verbose_name="Ordre d'affichage")

    class Meta:
        verbose_name = "Commission J.U.IN"
        verbose_name_plural = "Commissions J.U.IN"
        ordering = ['order', 'name']

    def __str__(self):
        return f"{self.code}, {self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def approved_members(self):
        return self.applications.filter(statut='approved').order_by('commission_role')


class JUINCommissionApplication(models.Model):
    """Candidature à une commission du J.U.IN"""
    STATUT_CHOICES = [
        ('pending', '⏳ En attente'),
        ('approved', '✅ Approuvé'),
        ('rejected', '❌ Rejeté'),
    ]
    ROLE_CHOICES = [
        ('president', 'Président(e)'),
        ('vice_president', 'Vice-Président(e)'),
        ('rapporteur', 'Rapporteur(e) Principal(e)'),
        ('rapporteur_adj', 'Rapporteur(e) Adjoint(e)'),
        ('membre', 'Membre'),
    ]
    LEVEL_CHOICES = [
        ('L1', 'Licence 1'), ('L2', 'Licence 2'), ('L3', 'Licence 3'),
        ('ICT-L1', 'ICT-L1'), ('ICT-L2', 'ICT-L2'), ('ICT-L3', 'ICT-L3'),
        ('M1', 'Master 1'), ('M2', 'Master 2'), ('PhD', 'Doctorat'), ('OTHER', 'Autre'),
    ]
    
    SCHOOL_CHOICES = [
        ('UY1-INFO', 'UY1, Département Informatique (COM.S.AS)'),
        ('ENSPY', 'ENSPY, École Nationale Supérieure Polytechnique'),
        ('STJEAN', 'Institut Saint-Jean'),
        ('SUPPTIC', "SUP'PTIC"),
        ('EBOLOWA', "Université d'Ebolowa"),
        ('OTHER', 'Autre établissement'),
    ]

    commission = models.ForeignKey(JUINCommission, on_delete=models.CASCADE, related_name='applications', verbose_name="Commission souhaitée")
    nom_prenom = models.CharField(max_length=200, verbose_name="Nom et Prénom")
    email = models.EmailField(verbose_name="Adresse e-mail")
    telephone = models.CharField(max_length=20, verbose_name="Numéro de téléphone")
    etablissement = models.CharField(max_length=20, choices=SCHOOL_CHOICES, verbose_name="Établissement")
    niveau = models.CharField(max_length=20, choices=LEVEL_CHOICES, verbose_name="Niveau d'études")
    photo = models.ImageField(upload_to='juin/applicants/', blank=True, null=True, verbose_name="Photo (portrait)")
    motivation = models.TextField(verbose_name="Message de motivation", blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='pending', verbose_name="Statut")
    commission_role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='membre', verbose_name="Rôle dans la commission")
    date_postulation = models.DateTimeField(auto_now_add=True, verbose_name="Date de candidature")
    date_traitement = models.DateTimeField(null=True, blank=True, verbose_name="Date de traitement")
    motif_rejet = models.TextField(blank=True, verbose_name="Motif du rejet (si rejeté)")

    class Meta:
        verbose_name = "Candidature Commission J.U.IN"
        verbose_name_plural = "Candidatures Commissions J.U.IN"
        ordering = ['-date_postulation']

    def __str__(self):
        return f"{self.nom_prenom} → {self.commission.code} ({self.get_statut_display()})"

    def save(self, *args, **kwargs):
        # Remove unique_together workaround (done via form validation instead)
        super().save(*args, **kwargs)


class JUINActivity(models.Model):
    """Activité / Agenda du J.U.IN"""
    TYPE_CHOICES = [
        ('conference', 'Conférence / Séminaire'),
        ('hackathon', 'Hackathon / Challenge'),
        ('atelier', 'Atelier pratique'),
        ('exposition', 'Exposition de projets'),
        ('pitch', 'Concours de Pitch'),
        ('sport', 'Activité Sportive (Foot, Basket...)'),
        ('gala', 'Soirée de Gala'),
        ('ceremonie', 'Cérémonie officielle'),
        ('autre', 'Autre'),
    ]

    edition = models.ForeignKey(JUINEdition, on_delete=models.CASCADE, related_name='activities', verbose_name="Édition")
    title = models.CharField(max_length=200, verbose_name="Titre de l'activité")
    description = models.TextField(verbose_name="Description")
    activity_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='conference', verbose_name="Type")
    date_activity = models.DateTimeField(verbose_name="Date et heure")
    location = models.CharField(max_length=200, blank=True, verbose_name="Salle / Lieu")
    speaker = models.CharField(max_length=200, blank=True, verbose_name="Intervenant(s)")
    cover_image = models.ImageField(upload_to='juin/activities/', blank=True, null=True, verbose_name="Photo / Affiche")
    gallery_album = models.ForeignKey('GalleryAlbum', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='juin_activities', verbose_name="Album galerie lié")
    is_featured = models.BooleanField(default=False, verbose_name="Activité phare")
    order = models.PositiveIntegerField(default=0, verbose_name="Ordre")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Activité J.U.IN"
        verbose_name_plural = "Activités J.U.IN"
        ordering = ['date_activity', 'order']

    def __str__(self):
        return f"{self.get_activity_type_display()}, {self.title}"


class JUINCompetition(models.Model):
    """Compétition spécifique au J.U.IN (Informatique ou Sport)"""
    COMP_TYPES = [
        ('hackathon', '💻 Hackathon 24H (Projet imposé)'),
        ('pitch', '💡 Concours Pitch Innovation (Projet libre)'),
        ('sport', '⚽ Sportive (Football, Basketball, Handball...)'),
        ('gaming', '🎮 E-Sport / Gaming'),
        ('other', 'Autre'),
    ]
    edition = models.ForeignKey(JUINEdition, on_delete=models.CASCADE, related_name='competitions', verbose_name="Édition")
    name = models.CharField(max_length=200, verbose_name="Nom de la compétition")
    slug = models.SlugField(blank=True, null=False, help_text="Laissé vide, sera généré automatiquement")
    comp_type = models.CharField(max_length=20, choices=COMP_TYPES, default='computer', verbose_name="Type")
    description = models.TextField(verbose_name="Description")
    rules = models.TextField(blank=True, verbose_name="Règles / Conditions d'admission")
    image = models.ImageField(upload_to='juin/competitions/', blank=True, null=True, verbose_name="Image illustrative")
    
    max_teams = models.PositiveIntegerField(default=16, verbose_name="Nombre maximum d'équipes")
    is_open = models.BooleanField(default=True, verbose_name="Inscriptions ouvertes")
    start_date = models.DateTimeField(verbose_name="Date et heure de début", blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            # Éviter les doublons
            counter = 1
            while JUINCompetition.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Compétition J.U.IN"
        verbose_name_plural = "Compétitions J.U.IN"

    def __str__(self):
        return f"{self.name}, J.U.IN {self.edition.edition_number}"



class JUINTeam(models.Model):
    """Équipe ou Candidat inscrit à une compétition"""
    STATUT_CHOICES = [
        ('pending', '⏳ En attente'),
        ('approved', '✅ Validée'),
        ('rejected', '❌ Refusée'),
    ]
    competition = models.ForeignKey(JUINCompetition, on_delete=models.CASCADE, related_name='teams', verbose_name="Compétition")
    name = models.CharField(max_length=200, verbose_name="Nom de l'équipe")
    
    captain_name = models.CharField(max_length=200, verbose_name="Nom du Capitaine / Responsable")
    captain_phone = models.CharField(max_length=30, verbose_name="Téléphone (WhatsApp)")
    captain_email = models.EmailField(verbose_name="Email")
    
    members_count = models.PositiveIntegerField(default=1, verbose_name="Nombre de membres")
    members_list = models.TextField(verbose_name="Liste des membres (Noms & Prénoms)", help_text="Un par ligne")
    
    project_title = models.CharField(max_length=200, blank=True, verbose_name="Titre du projet (si informatique)")
    project_description = models.TextField(blank=True, verbose_name="Description du projet / Composition équipe")
    school = models.CharField(max_length=50, choices=SCHOOL_CHOICES, default='UY1', verbose_name="Établissement")
    
    logo = models.ImageField(upload_to='juin/teams/', blank=True, null=True, verbose_name="Logo ou Photo d'équipe")
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='pending', verbose_name="Statut")
    
    date_registration = models.DateTimeField(auto_now_add=True, verbose_name="Date d'inscription")

    class Meta:
        verbose_name = "Équipe / Candidat J.U.IN"
        verbose_name_plural = "Équipes / Candidats J.U.IN"
        ordering = ['-date_registration']

    def __str__(self):
        return f"{self.name} ({self.competition.name})"


class JUINDonation(models.Model):
    """Don / Soutien à l'édition J.U.IN avec paiement Mobile Money"""
    PAYMENT_CHOICES = [
        ('mtn', 'MTN Mobile Money'),
        ('orange', 'Orange Money'),
        ('cb', 'Carte Bancaire'),
        ('especes', 'Espèces'),
        ('autre', 'Autre'),
    ]
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('initiated', 'Initié, en cours'),
        ('completed', 'Payé ✅'),
        ('failed', 'Échoué'),
        ('cancelled', 'Annulé'),
    ]

    edition = models.ForeignKey(JUINEdition, on_delete=models.CASCADE, related_name='donations', verbose_name="Édition")
    nom_prenom = models.CharField(max_length=200, verbose_name="Nom du donateur")
    email = models.EmailField(blank=True, verbose_name="Email (optionnel)")
    telephone = models.CharField(max_length=30, blank=True, verbose_name="Téléphone Mobile Money")
    montant = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Montant (FCFA)")
    type_paiement = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='mtn', verbose_name="Mode de paiement")
    message = models.CharField(max_length=300, blank=True, verbose_name="Message public (optionnel)")
    is_anonymous = models.BooleanField(default=False, verbose_name="Afficher anonymement")
    is_confirmed = models.BooleanField(default=False, verbose_name="Don confirmé/reçu")
    date_don = models.DateTimeField(auto_now_add=True, verbose_name="Date du don")
    # FreemoPay payment tracking
    freemopay_reference = models.CharField(max_length=200, blank=True, verbose_name="Référence FreemoPay")
    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending',
        verbose_name="Statut paiement"
    )
    external_id = models.CharField(max_length=100, blank=True, verbose_name="ID externe (UUID)")

    class Meta:
        verbose_name = "Don J.U.IN"
        verbose_name_plural = "Dons J.U.IN"
        ordering = ['-date_don']

    def __str__(self):
        return f"{self.nom_prenom}, {self.montant} FCFA ({self.get_type_paiement_display()})"

    @property
    def display_name(self):
        return "Donateur Anonyme" if self.is_anonymous else self.nom_prenom


class Donation(models.Model):
    """Modèle pour les dons à l'association COMSAS (via Freemopay Mobile Money)"""
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('initiated', 'Initié'),
        ('completed', 'Confirmé'),
        ('failed', 'Échoué'),
        ('cancelled', 'Annulé'),
    ]

    nom_prenom = models.CharField(max_length=200, verbose_name="Nom et prénom du donateur")
    email = models.EmailField(blank=True, null=True, verbose_name="Adresse email")
    telephone = models.CharField(max_length=30, verbose_name="Numéro Mobile Money (MTN / Orange)")
    montant = models.DecimalField(max_digits=12, decimal_places=0, verbose_name="Montant du don (FCFA)")
    message = models.TextField(blank=True, verbose_name="Message de soutien")
    is_public = models.BooleanField(
        default=True,
        verbose_name="Afficher mon don publiquement dans l'historique",
        help_text="Si décoché, votre don apparaîtra comme 'Donateur Anonyme'"
    )
    is_confirmed = models.BooleanField(default=False, verbose_name="Paiement confirmé")
    date_don = models.DateTimeField(auto_now_add=True, verbose_name="Date du don")
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name="Date de confirmation")
    
    # FreemoPay payment tracking
    freemopay_reference = models.CharField(max_length=200, blank=True, verbose_name="Référence FreemoPay")
    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending',
        verbose_name="Statut du paiement"
    )
    external_id = models.CharField(max_length=100, unique=True, verbose_name="ID de transaction")

    class Meta:
        verbose_name = "Don Association"
        verbose_name_plural = "Dons Association"
        ordering = ['-date_don']

    def __str__(self):
        return f"{self.nom_prenom} - {self.montant} FCFA ({self.payment_status})"

    @property
    def display_name(self):
        return self.nom_prenom if self.is_public else "Donateur Anonyme"


class JUINCandidate(models.Model):
    """Candidat(e) au concours Miss & Mister J.U.IN 2026"""
    STATUS_CHOICES = [
        ('pending', '⏳ En attente'),
        ('approved', '✅ Approuvé'),
        ('rejected', '❌ Rejeté'),
    ]
    CANDIDATE_TYPES = [
        ('miss', 'Miss'),
        ('mister', 'Mister'),
    ]

    edition = models.ForeignKey('JUINEdition', on_delete=models.CASCADE, related_name='candidates', verbose_name="Édition")
    name = models.CharField(max_length=200, verbose_name="Nom complet")
    candidate_type = models.CharField(max_length=20, choices=CANDIDATE_TYPES, verbose_name="Type de candidat")
    age = models.PositiveIntegerField(verbose_name="Âge")
    level = models.CharField(max_length=50, verbose_name="Niveau d'étude")
    school = models.CharField(max_length=50, choices=SCHOOL_CHOICES, verbose_name="Établissement")
    phone = models.CharField(max_length=20, verbose_name="Téléphone (WhatsApp)")
    email = models.EmailField(verbose_name="Email", blank=True, null=True)
    description = models.TextField(verbose_name="Biographie / Motivations")
    image = models.ImageField(upload_to='juin/candidates/', verbose_name="Photo Principale")
    image2 = models.ImageField(upload_to='juin/candidates/gallery/', blank=True, null=True, verbose_name="Photo 2 (Galerie)")
    image3 = models.ImageField(upload_to='juin/candidates/gallery/', blank=True, null=True, verbose_name="Photo 3 (Galerie)")
    image4 = models.ImageField(upload_to='juin/candidates/gallery/', blank=True, null=True, verbose_name="Photo 4 (Galerie)")
    video_url = models.URLField(blank=True, null=True, verbose_name="Lien Vidéo Présentation")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Statut")
    
    votes_count = models.IntegerField(default=0, verbose_name="Nombre de votes")
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Revenus générés (FCFA)")
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Candidat(e) Miss/Mister J.U.IN"
        verbose_name_plural = "Candidats Miss/Mister J.U.IN"
        ordering = ['-votes_count', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_candidate_type_display()})"


class JUINVote(models.Model):
    """Vote pour le concours Miss & Mister J.U.IN"""
    VOTE_STATUS = [
        ('pending', 'En attente'),
        ('processing', 'En cours'),
        ('completed', 'Confirmé ✅'),
        ('failed', 'Échoué ❌'),
        ('cancelled', 'Annulé'),
    ]

    edition = models.ForeignKey('JUINEdition', on_delete=models.CASCADE, verbose_name="Édition")
    candidate = models.ForeignKey(JUINCandidate, on_delete=models.CASCADE, related_name='votes', verbose_name="Candidat")
    
    voter_name = models.CharField(max_length=200, blank=True, null=True, verbose_name="Nom du Votant")
    voter_phone = models.CharField(max_length=20, verbose_name="Téléphone Votant")
    voter_school = models.CharField(max_length=200, blank=True, null=True, verbose_name="Établissement du Votant")
    operator = models.CharField(max_length=20, blank=True, null=True, verbose_name="Opérateur")
    is_anonymous = models.BooleanField(default=False, verbose_name="Vote Anonyme")
    
    vote_count = models.IntegerField(default=1, verbose_name="Nombre de voix")
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Montant payé (FCFA)")
    
    transaction_id = models.CharField(max_length=100, unique=True, null=True, blank=True, verbose_name="ID Transaction")
    payment_reference = models.CharField(max_length=100, blank=True, null=True, verbose_name="Référence Paiement")
    withdrawal_reference = models.CharField(max_length=100, blank=True, null=True, verbose_name="Référence Retrait")
    status = models.CharField(max_length=20, choices=VOTE_STATUS, default='pending', verbose_name="Statut")
    
    ip_address = models.GenericIPAddressField(verbose_name="Adresse IP", null=True, blank=True)
    user_agent = models.TextField(blank=True, null=True, verbose_name="User Agent")
    
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True, verbose_name="Date de confirmation")

    class Meta:
        verbose_name = "Vote Miss/Mister J.U.IN"
        verbose_name_plural = "Votes Miss/Mister J.U.IN"
        ordering = ['-created_at']

    def __str__(self):
        return f"Vote pour {self.candidate.name} par {self.voter_phone}"


class JUINSponsor(models.Model):
    """Sponsors et partenaires du J.U.IN 2026"""
    TIER_CHOICES = [
        ('gold', '🥇 Sponsor Or (500 000 F+)'),
        ('silver', '🥈 Sponsor Argent (200 000 F+)'),
        ('bronze', '🥉 Sponsor Bronze (100 000 F+)'),
        ('partner', '🤝 Partenaire Technique'),
        ('institution', '🏛️ Institution / Soutien académique'),
        ('media', '📺 Partenaire Médias'),
    ]
    STATUT_CHOICES = [
        ('pending', '⏳ Demande en attente'),
        ('approved', '✅ Approuvé, visible'),
        ('rejected', '❌ Refusé'),
    ]

    edition = models.ForeignKey(
        JUINEdition, on_delete=models.CASCADE, related_name='sponsors',
        verbose_name="Édition"
    )
    company_name = models.CharField(max_length=200, verbose_name="Nom de l'entreprise / institution")
    logo = models.ImageField(upload_to='juin/sponsors/', blank=True, null=True, verbose_name="Logo")
    website = models.URLField(blank=True, verbose_name="Site web")
    tier = models.CharField(max_length=20, choices=TIER_CHOICES, default='bronze', verbose_name="Niveau de partenariat")
    
    # Contact de la demande
    contact_name = models.CharField(max_length=200, verbose_name="Nom du responsable")
    contact_email = models.EmailField(verbose_name="Email de contact")
    contact_phone = models.CharField(max_length=30, blank=True, verbose_name="Téléphone")
    
    # Description
    description = models.TextField(blank=True, verbose_name="Description / offre de partenariat")
    contribution = models.CharField(max_length=500, blank=True, verbose_name="Contribution proposée (financière, matérielle, services...)")
    
    # Statut
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='pending', verbose_name="Statut")
    is_featured = models.BooleanField(default=False, verbose_name="Mettre en avant")
    order = models.PositiveIntegerField(default=0, verbose_name="Ordre d'affichage")
    
    # Admin notes
    admin_notes = models.TextField(blank=True, verbose_name="Notes internes (admin)")
    date_demande = models.DateTimeField(auto_now_add=True, verbose_name="Date de la demande")
    date_traitement = models.DateTimeField(null=True, blank=True, verbose_name="Date de traitement")

    class Meta:
        verbose_name = "Sponsor / Partenaire J.U.IN"
        verbose_name_plural = "Sponsors / Partenaires J.U.IN"
        ordering = ['order', 'tier', 'company_name']

    def __str__(self):
        return f"{self.company_name}, {self.get_tier_display()} ({self.get_statut_display()})"

    @property
    def tier_color(self):
        colors = {
            'gold': '#eab308', 'silver': '#94a3b8', 'bronze': '#b45309',
            'partner': '#06b6d4', 'institution': '#8b5cf6', 'media': '#f43f5e',
        }
        return colors.get(self.tier, '#6b7280')

# ---------------------------------------------------------
# NOUVEAUX MODULES: RESSOURCES ACADEMIQUES & JOB BOARD
# ---------------------------------------------------------

RESOURCE_TYPE_CHOICES = [
    ('exam', 'Ancienne Épreuve'),
    ('tutorial', 'Tutoriel / Guide'),
    ('course', 'Support de Cours'),
    ('td', 'Fiche de TD/TP'),
    ('other', 'Autre'),
]

NIVEAU_CHOICES = [
    ('L1', 'Licence 1'), ('L2', 'Licence 2'), ('L3', 'Licence 3'),
    ('ICT-L1', 'ICT4D L1'), ('ICT-L2', 'ICT4D L2'), ('ICT-L3', 'ICT4D L3'),
    ('M1', 'Master 1'), ('M2', 'Master 2'),
]

class AcademicResource(models.Model):
    """Modèle pour les ressources académiques partagées par/pour les étudiants."""
    title = models.CharField(max_length=200, verbose_name="Titre de la ressource")
    resource_type = models.CharField(max_length=20, choices=RESOURCE_TYPE_CHOICES, verbose_name="Type de document")
    niveau = models.CharField(max_length=50, choices=NIVEAU_CHOICES, verbose_name="Niveau d'études")
    subject = models.CharField(max_length=100, verbose_name="Matière / Unité d'enseignement")
    description = models.TextField(blank=True, verbose_name="Description brève", help_text="Facultatif")
    file = models.FileField(upload_to='academic_resources/', verbose_name="Document (PDF/ZIP/DOC)")
    uploaded_by = models.ForeignKey('Member', on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Partagé par")
    is_approved = models.BooleanField(default=False, verbose_name="Approuvé pour publication")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "Ressource Académique"
        verbose_name_plural = "Ressources Académiques"
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.title} ({self.subject} - {self.niveau})"

OFFER_TYPE_CHOICES = [
    ('stage_acad', 'Stage Académique'),
    ('stage_pro', 'Stage Professionnel'),
    ('emploi', 'Emploi (CDD/CDI)'),
    ('freelance', 'Mission Freelance / Projet'),
]

class JobOffer(models.Model):
    """Modèle pour les offres de stages/emplois proposées par le réseau (Alumni ou partenaires)."""
    title = models.CharField(max_length=200, verbose_name="Intitulé du poste")
    company = models.CharField(max_length=150, verbose_name="Entreprise")
    location = models.CharField(max_length=150, verbose_name="Localisation")
    offer_type = models.CharField(max_length=20, choices=OFFER_TYPE_CHOICES, verbose_name="Type de contrat")
    description = RichTextField(verbose_name="Description et missions")
    requirements = models.TextField(blank=True, verbose_name="Pré-requis / Profil recherché", help_text="Technologies, compétences, etc.")
    posted_by = models.ForeignKey('Member', on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Partagé par (Membre/Alumni)")
    apply_link = models.CharField(max_length=255, verbose_name="Lien ou Email pour postuler")
    deadline = models.DateField(blank=True, null=True, verbose_name="Date limite de candidature")
    is_approved = models.BooleanField(default=False, verbose_name="Approuvé pour publication")
    is_active = models.BooleanField(default=True, verbose_name="Offre ouverte")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Offre Pro (Alumni)"
        verbose_name_plural = "Offres Pro (Alumni/Partenaires)"
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.title} chez {self.company}"


# =============================================================================
# MODULE COFESTI (FESTI-NOËL COMSAS), ÉDITIONS PÉRENNES & CONFIGURABLES
# =============================================================================

class CofestiEdition(models.Model):
    """Édition du Festi-Noël (COFESTI) configurable pour chaque année académique."""
    year = models.PositiveIntegerField(unique=True, default=2026, verbose_name="Année de l'édition")
    edition_number = models.PositiveIntegerField(default=1, verbose_name="Numéro de l'édition")
    title = models.CharField(max_length=255, default="COFESTI 2026, Festi-Noël du Département d'Informatique", verbose_name="Titre de l'édition")
    theme = models.CharField(max_length=300, default="Accueil, Parrainage & Festivités de Fin d'Année", verbose_name="Thème officiel")
    slogan = models.CharField(max_length=200, default="Célébrer • Fédérer • Exceller", verbose_name="Slogan")
    description = models.TextField(default="Le COFESTI réunit tous les étudiants du Département d'Informatique de l'Université de Yaoundé 1 pour les festivités de fin d'année, l'accueil et le parrainage des nouveaux camarades, les grands tournois sportifs, les jeux vidéo, les sorties pique-niques & cinéma, et la soirée de prestige.", verbose_name="Description officielle")
    
    start_date = models.DateField(default="2026-12-01", verbose_name="Date de début")
    end_date = models.DateField(default="2026-12-23", verbose_name="Date de fin")
    location = models.CharField(max_length=255, default="Campus Université de Yaoundé I (Restaurant N°2 & Stade)", verbose_name="Lieux principaux")
    cover_image = models.ImageField(upload_to='cofesti/covers/', blank=True, null=True, verbose_name="Image de couverture")
    
    # Hymne Officiel Football / Festivités
    anthem_audio = models.FileField(upload_to='cofesti/audio/', blank=True, null=True, verbose_name="Fichier Audio de l'Hymne")
    anthem_title = models.CharField(max_length=200, default="Before the Whistle (Hymne Officiel Football)", verbose_name="Titre de l'hymne")
    
    # Statut global
    is_active = models.BooleanField(default=True, verbose_name="Édition active en cours")
    
    # Contrôles des modules
    miss_master_active = models.BooleanField(default=True, verbose_name="Concours Miss & Master activé")
    miss_master_voting_open = models.BooleanField(default=True, verbose_name="Votes Miss & Master ouverts")
    miss_master_results_published = models.BooleanField(default=False, verbose_name="Publier les résultats finaux Miss & Master")
    
    the_voice_active = models.BooleanField(default=True, verbose_name="Finale The Voice activée")
    the_voice_voting_open = models.BooleanField(default=True, verbose_name="Votes The Voice ouverts")
    
    sports_active = models.BooleanField(default=True, verbose_name="Compétitions sportives activées")
    sports_registrations_open = models.BooleanField(default=True, verbose_name="Inscriptions aux sports ouvertes")
    
    games_active = models.BooleanField(default=True, verbose_name="Jeux de salle & stratégie activés")
    games_registrations_open = models.BooleanField(default=True, verbose_name="Inscriptions aux jeux ouvertes")
    
    picnics_active = models.BooleanField(default=True, verbose_name="Pique-niques & Cinéma activés")
    picnics_booking_open = models.BooleanField(default=True, verbose_name="Réservations pique-niques ouvertes")
    
    sponsorship_gala_active = models.BooleanField(default=True, verbose_name="Soirée de Parrainage & Gala activée")
    sponsorship_registrations_open = models.BooleanField(default=True, verbose_name="Inscriptions parrainage ouvertes")
    
    # Tarification (en FCFA)
    vote_unit_price = models.DecimalField(max_digits=8, decimal_places=2, default=100.00, verbose_name="Tarif unitaire d'un vote (FCFA)")
    mentee_gala_fee = models.DecimalField(max_digits=10, decimal_places=2, default=5000.00, verbose_name="Contribution Filleul (FCFA)")
    mentor_gala_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Contribution Parrain (FCFA)")

    # Capacités & Places disponibles
    sponsorship_max_places = models.PositiveIntegerField(default=350, verbose_name="Nombre de places Parrainage & Gala")
    miss_master_max_places = models.PositiveIntegerField(default=30, verbose_name="Places Candidats Miss & Master")
    
    # Supervision & Direction du Comité
    supervisor_name = models.CharField(max_length=200, default="NGUE MBONG André Fitzgerald", verbose_name="Superviseur Général (VP Culture & Sport)")
    president_name = models.CharField(max_length=200, default="OLA DURREL", verbose_name="Président du COFESTI")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Édition COFESTI"
        verbose_name_plural = "Éditions COFESTI"
        ordering = ['-year']

    def __str__(self):
        return f"COFESTI {self.year}, {self.title}"

    def save(self, *args, **kwargs):
        if self.is_active:
            # S'assurer qu'une seule édition est active à la fois
            CofestiEdition.objects.exclude(pk=self.pk).update(is_active=False)
        super().save(*args, **kwargs)

    @classmethod
    def get_current(cls):
        """Récupère l'édition active ou la plus récente, ou provisionne automatiquement l'édition par défaut"""
        current = cls.objects.filter(is_active=True).first()
        if not current:
            current = cls.objects.order_by('-year').first()
        if not current:
            import datetime
            try:
                current, _ = cls.objects.get_or_create(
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
            except Exception:
                current = cls.objects.first()
        return current


class CofestiCandidate(models.Model):
    """Candidats aux concours Miss & Master et Finale The Voice du COFESTI."""
    CONTEST_TYPES = [
        ('miss', 'Miss Département'),
        ('master', 'Master Département'),
        ('voice', 'Finale The Voice'),
    ]
    STATUS_CHOICES = [
        ('pending', 'En attente de validation'),
        ('approved', 'Validé pour le vote'),
        ('rejected', 'Refusé'),
    ]
    
    edition = models.ForeignKey(CofestiEdition, on_delete=models.CASCADE, related_name='candidates', verbose_name="Édition COFESTI")
    contest_type = models.CharField(max_length=20, choices=CONTEST_TYPES, default='miss', verbose_name="Type de concours")
    number = models.PositiveIntegerField(default=1, verbose_name="Numéro de candidat")
    name = models.CharField(max_length=200, verbose_name="Nom complet")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Téléphone WhatsApp")
    email = models.EmailField(blank=True, verbose_name="Adresse e-mail")
    age = models.PositiveIntegerField(null=True, blank=True, verbose_name="Âge")
    level = models.CharField(max_length=50, default="Licence 1", verbose_name="Niveau d'étude")
    specialty = models.CharField(max_length=500, blank=True, verbose_name="Filière / Spécialité")
    photo = models.ImageField(upload_to='cofesti/candidates/', blank=True, null=True, verbose_name="Photo de présentation principale")
    campaign_message = models.CharField(max_length=500, blank=True, verbose_name="Message de campagne / Slogan")
    bio = models.TextField(blank=True, verbose_name="Biographie, motivation ou présentation")
    video_url = models.URLField(blank=True, null=True, verbose_name="Lien vidéo (YouTube / TikTok / etc.)")

    application_fee = models.DecimalField(max_digits=10, decimal_places=2, default=2000, verbose_name="Frais de candidature (FCFA)")
    is_paid = models.BooleanField(default=False, verbose_name="Frais de candidature payés")
    pay_later = models.BooleanField(default=False, verbose_name="Payer plus tard (Auprès du comité)")
    transaction_id = models.CharField(max_length=100, blank=True, null=True, verbose_name="ID Transaction candidature")
    
    votes_count = models.PositiveIntegerField(default=0, verbose_name="Nombre total de votes")
    total_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="Revenus générés (FCFA)")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Statut de la candidature")
    is_approved = models.BooleanField(default=False, verbose_name="Candidat approuvé pour le vote")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Candidat COFESTI (Miss / Master / The Voice)"
        verbose_name_plural = "Candidats COFESTI"
        ordering = ['-votes_count', 'number', 'name']

    def __str__(self):
        return f"[{self.get_contest_type_display()}] #{self.number} {self.name} ({self.votes_count} voix)"

    def all_photos_list(self):
        """Retourne la liste ordonnée de toutes les photos du candidat (1 à 5 photos)"""
        items = []
        if self.photo:
            items.append({
                'url': self.photo.url,
                'caption': self.campaign_message or self.name,
                'is_main': True
            })
        for p in self.photos.all():
            if p.image:
                items.append({
                    'url': p.image.url,
                    'caption': p.caption or f"Photo de {self.name}",
                    'is_main': False
                })
        return items


class CofestiCandidatePhoto(models.Model):
    """Galerie photos additionnelles du candidat (jusqu'à 5 photos au total par candidat)."""
    candidate = models.ForeignKey(CofestiCandidate, on_delete=models.CASCADE, related_name='photos', verbose_name="Candidat")
    image = models.ImageField(upload_to='cofesti/candidates/gallery/', verbose_name="Photo")
    caption = models.CharField(max_length=200, blank=True, verbose_name="Légende (ex: Tenue de gala, Tenue traditionnelle)")
    order = models.PositiveIntegerField(default=1, verbose_name="Ordre d'affichage")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Photo supplémentaire de candidat"
        verbose_name_plural = "Photos supplémentaires de candidats"
        ordering = ['order', 'created_at']

    def __str__(self):
        return f"Photo #{self.order}, {self.candidate.name}"


class CofestiVote(models.Model):
    """Vote en ligne pour un candidat COFESTI (au tarif officiel de 100 FCFA par voix)."""
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('completed', 'Confirmé (Payé)'),
        ('failed', 'Échoué'),
        ('cancelled', 'Annulé'),
    ]

    edition = models.ForeignKey(CofestiEdition, on_delete=models.CASCADE, related_name='votes', verbose_name="Édition COFESTI")
    candidate = models.ForeignKey(CofestiCandidate, on_delete=models.CASCADE, related_name='candidate_votes', verbose_name="Candidat")
    
    vote_count = models.PositiveIntegerField(default=1, verbose_name="Nombre de voix")
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=100.00, verbose_name="Montant total payé (FCFA)")
    
    voter_name = models.CharField(max_length=200, blank=True, null=True, verbose_name="Nom du votant (facultatif)")
    voter_phone = models.CharField(max_length=20, verbose_name="Numéro de téléphone de paiement")
    operator = models.CharField(max_length=20, blank=True, null=True, verbose_name="Opérateur (Orange Money / MTN MoMo)")
    
    transaction_id = models.CharField(max_length=100, unique=True, verbose_name="ID Unique de Transaction")
    payment_reference = models.CharField(max_length=100, blank=True, null=True, verbose_name="Référence Passerelle")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="Statut du vote")
    
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name="Adresse IP")
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Vote COFESTI"
        verbose_name_plural = "Votes COFESTI"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.vote_count} vote(s) pour #{self.candidate.number} {self.candidate.name} ({self.status})"

    def mark_as_completed(self):
        """Valide le paiement et crédite instantanément le compteur du candidat."""
        if self.status != 'completed':
            self.status = 'completed'
            self.completed_at = timezone.now()
            self.save(update_fields=['status', 'completed_at'])
            
            # Mise à jour atomique du candidat
            c = self.candidate
            c.votes_count = models.F('votes_count') + self.vote_count
            c.total_revenue = models.F('total_revenue') + self.amount
            c.save(update_fields=['votes_count', 'total_revenue'])
            c.refresh_from_db()


class CofestiSportTournament(models.Model):
    """Disciplines sportives et tournois de jeux au programme du COFESTI."""
    TOURNAMENT_CATEGORIES = [
        ('football_m', 'Football Masculin (30 000 / 25 000 FCFA)'),
        ('football_f', 'Football Féminin (15 000 FCFA)'),
        ('basketball_m', 'Basketball Masculin (30 000 FCFA)'),
        ('basketball_f', 'Basketball Féminin (15 000 FCFA)'),
        ('handball', 'Handball Féminin & Masculin (15 000 FCFA)'),
        ('volleyball', 'Volley-ball'),
        ('tennis', 'Tennis (Masculin, Féminin & Mixte)'),
        ('gaming_fifa', 'Jeux de Salle, FIFA'),
        ('gaming_storm', 'Jeux de Salle, Naruto Storm'),
        ('gaming_cod', 'Jeux de Salle, Call of Duty'),
        ('strategy_chess', 'Jeux de Stratégie, Échecs'),
        ('strategy_ludo', 'Jeux de Stratégie, Ludo'),
        ('virtual_other', 'Défis Virtuels (Boxe, Neck Dance)'),
    ]

    edition = models.ForeignKey(CofestiEdition, on_delete=models.CASCADE, related_name='tournaments', verbose_name="Édition")
    category = models.CharField(max_length=50, choices=TOURNAMENT_CATEGORIES, verbose_name="Discipline")
    title = models.CharField(max_length=200, verbose_name="Intitulé du tournoi / de l'épreuve")
    registration_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Frais d'inscription par équipe / joueur (FCFA)")
    rules_summary = models.TextField(blank=True, verbose_name="Règles et format de jeu")
    location = models.CharField(max_length=200, default="Stade du campus UY1 / Salle dédiée", verbose_name="Lieu")
    is_open = models.BooleanField(default=True, verbose_name="Inscriptions ouvertes")
    max_teams = models.PositiveIntegerField(default=16, verbose_name="Nombre max d'équipes / places")
    order = models.PositiveIntegerField(default=0, verbose_name="Ordre d'affichage")

    @property
    def registered_count(self):
        return self.teams.count()

    @property
    def remaining_places(self):
        return max(0, self.max_teams - self.registered_count)

    @property
    def progress_percent(self):
        if not self.max_teams:
            return 0
        return min(100, int(round((self.registered_count / self.max_teams) * 100)))

    class Meta:
        verbose_name = "Tournoi / Discipline Sportive COFESTI"
        verbose_name_plural = "Tournois & Disciplines COFESTI"
        ordering = ['order', 'title']

    def __str__(self):
        return f"{self.title} ({self.registration_fee:,.0f} FCFA)"


class CofestiTeam(models.Model):
    """Équipe ou joueur inscrit à un tournoi sportif ou jeu du COFESTI."""
    tournament = models.ForeignKey(CofestiSportTournament, on_delete=models.CASCADE, related_name='teams', verbose_name="Tournoi")
    name = models.CharField(max_length=200, verbose_name="Nom de l'équipe / Joueur")
    level_or_class = models.CharField(max_length=100, verbose_name="Promotion / Classe représentée")
    captain_name = models.CharField(max_length=200, verbose_name="Capitaine / Responsable")
    captain_phone = models.CharField(max_length=20, verbose_name="Téléphone WhatsApp")
    captain_email = models.EmailField(blank=True, verbose_name="Email")
    players_list = models.TextField(blank=True, verbose_name="Liste des joueurs / effectif")
    is_confirmed = models.BooleanField(default=False, verbose_name="Inscription confirmée / Réglée")
    pay_later = models.BooleanField(default=False, verbose_name="Payer plus tard (À contacter par le comité)")
    transaction_id = models.CharField(max_length=100, blank=True, null=True, verbose_name="ID Transaction")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Équipe / Participant Sportif COFESTI"
        verbose_name_plural = "Équipes & Participants Sportifs COFESTI"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name}, {self.tournament.title} ({self.level_or_class})"


class CofestiPicnic(models.Model):
    """Sorties pique-niques et projections cinéma de décembre."""
    edition = models.ForeignKey(CofestiEdition, on_delete=models.CASCADE, related_name='picnics', verbose_name="Édition")
    theme = models.CharField(max_length=255, verbose_name="Thème de la sortie")
    location = models.CharField(max_length=255, verbose_name="Lieu de rendez-vous")
    picnic_date = models.DateField(verbose_name="Date du pique-nique")
    cinema_date = models.DateField(verbose_name="Date de la séance cinéma")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=5000.00, verbose_name="Frais par personne (FCFA)")
    description = models.TextField(blank=True, verbose_name="Description / Ambiance")
    is_active = models.BooleanField(default=True, verbose_name="Sortie ouverte aux réservations")
    max_places = models.PositiveIntegerField(default=100, verbose_name="Nombre de places max")
    order = models.PositiveIntegerField(default=1, verbose_name="Ordre chronologique")

    @property
    def registered_count(self):
        return self.bookings.count()

    @property
    def remaining_places(self):
        return max(0, self.max_places - self.registered_count)

    @property
    def progress_percent(self):
        if not self.max_places:
            return 0
        return min(100, int(round((self.registered_count / self.max_places) * 100)))

    class Meta:
        verbose_name = "Pique-Nique & Cinéma COFESTI"
        verbose_name_plural = "Pique-Niques & Cinéma COFESTI"
        ordering = ['order', 'picnic_date']

    def __str__(self):
        return f"Thème: {self.theme}, {self.location} ({self.price:,.0f} FCFA)"


class CofestiPicnicBooking(models.Model):
    """Réservation d'un pass pour un pique-nique et cinéma du COFESTI."""
    picnic = models.ForeignKey(CofestiPicnic, on_delete=models.CASCADE, related_name='bookings', verbose_name="Sortie choisie")
    full_name = models.CharField(max_length=200, verbose_name="Nom et prénom")
    phone = models.CharField(max_length=20, verbose_name="Téléphone WhatsApp")
    email = models.EmailField(blank=True, verbose_name="Email")
    level = models.CharField(max_length=50, blank=True, verbose_name="Niveau d'étude")
    ticket_code = models.CharField(max_length=30, unique=True, verbose_name="Code Pass d'accès")
    is_paid = models.BooleanField(default=False, verbose_name="Payé")
    pay_later = models.BooleanField(default=False, verbose_name="Payer plus tard (À contacter par le comité)")
    transaction_id = models.CharField(max_length=100, blank=True, null=True, verbose_name="ID Transaction")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Réservation Pique-Nique COFESTI"
        verbose_name_plural = "Réservations Pique-Nique COFESTI"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name}, {self.picnic.theme} ({self.ticket_code})"


class CofestiSponsorshipRegistration(models.Model):
    """Inscription à la Soirée de Parrainage & Gala Festi-Noël (Restaurant N°2)."""
    ROLE_CHOICES = [
        ('mentee', 'Filleul (Nouveau étudiant L1/ICT-L1, 5 000 FCFA)'),
        ('mentor', 'Parrain / Co-parrain (L2, L3, Master, Doctorat, Gratuit)'),
    ]

    edition = models.ForeignKey(CofestiEdition, on_delete=models.CASCADE, related_name='sponsorship_registrations', verbose_name="Édition")
    role_type = models.CharField(max_length=20, choices=ROLE_CHOICES, verbose_name="Rôle au parrainage")
    full_name = models.CharField(max_length=200, verbose_name="Nom et prénom")
    phone = models.CharField(max_length=20, verbose_name="Téléphone WhatsApp")
    email = models.EmailField(verbose_name="Email")
    level = models.CharField(max_length=50, verbose_name="Niveau d'étude")
    specialty_or_wish = models.CharField(max_length=150, verbose_name="Spécialité / Filière souhaitée ou exercée")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Montant de la contribution (FCFA)")
    ticket_code = models.CharField(max_length=30, unique=True, verbose_name="Code Billet / Certificat")
    is_confirmed = models.BooleanField(default=False, verbose_name="Contribution confirmée / Payée")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Inscription Soirée de Parrainage COFESTI"
        verbose_name_plural = "Inscriptions Soirée de Parrainage COFESTI"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_role_type_display()} : {self.full_name} ({self.ticket_code})"


class CofestiOrganizingMember(models.Model):
    """Membres officiels du comité d'organisation du COFESTI (Décision N° 095/26)."""
    BLOC_CHOICES = [
        ('bloc1', 'Bloc I, Bureau du Comité'),
        ('bloc2', 'Bloc II, Membres du Comité'),
    ]

    edition = models.ForeignKey(CofestiEdition, on_delete=models.CASCADE, related_name='committee_members', verbose_name="Édition")
    bloc = models.CharField(max_length=20, choices=BLOC_CHOICES, default='bloc1', verbose_name="Bloc du comité")
    role = models.CharField(max_length=150, verbose_name="Poste / Rôle officiel")
    name = models.CharField(max_length=200, verbose_name="Nom et prénom(s)")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Contact (facultatif)")
    order = models.PositiveIntegerField(default=0, verbose_name="Ordre d'affichage")

    class Meta:
        verbose_name = "Membre du Comité COFESTI"
        verbose_name_plural = "Membres du Comité COFESTI"
        ordering = ['bloc', 'order', 'name']

    def __str__(self):
        return f"[{self.get_bloc_display()}] {self.role}, {self.name}"



class CofestiPayout(models.Model):
    """Retrait officiel des fonds Propenta Pay vers les comptes verrouillés de la trésorerie COM.S.AS."""
    METHOD_CHOICES = [
        ('ORANGE_MONEY', 'Orange Money, 658 56 03 93 (Mbakop Tchoupa Merveilles Gloria)'),
        ('MTN_MOMO', 'MTN Mobile Money, 653 82 95 79 (Uriel Feuatsap)'),
    ]
    STATUS_CHOICES = [
        ('initiated', 'Initié'),
        ('pending', 'En cours'),
        ('completed', 'Réussi (Versé)'),
        ('failed', 'Échoué'),
    ]

    method = models.CharField(max_length=20, choices=METHOD_CHOICES, verbose_name="Opérateur Mobile Money")
    recipient_name = models.CharField(max_length=150, verbose_name="Bénéficiaire officiel (Verrouillé)")
    recipient_phone = models.CharField(max_length=30, verbose_name="Numéro officiel (Verrouillé)")
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Montant retiré (FCFA)")
    transaction_ref = models.CharField(max_length=150, blank=True, verbose_name="Référence Propenta Pay")
    external_tx_id = models.CharField(max_length=150, blank=True, verbose_name="ID Externe")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='initiated', verbose_name="Statut")
    error_reason = models.TextField(blank=True, verbose_name="Détail / Erreur éventuelle")
    initiated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Initié par (Admin)")
    notes = models.CharField(max_length=255, blank=True, verbose_name="Motif / Note de trésorerie")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Retrait Trésorerie Propenta Pay"
        verbose_name_plural = "Retraits Trésorerie Propenta Pay"
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.method}] {self.amount:,.0f} FCFA -> {self.recipient_name} ({self.get_status_display()})"

import qrcode
from io import BytesIO
from django.core.files import File
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from django.conf import settings
from django.urls import reverse
import os
from django.core.mail import EmailMessage
from reportlab.lib import colors

def generate_member_card(member):
    """
    Génère une carte de membre officielle au format PDF.
    Taille standard CR80 (85.6mm x 54mm) - Charte officielle Rose et Blanc du COMSAS.
    """
    from reportlab.lib.units import mm
    
    width, height = 85.6 * mm, 54 * mm
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=(width, height))
    
    # 1. Fond blanc pur (AUCUN QUADRILLAGE)
    c.setFillColor(colors.white)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    
    # 2. Couleurs officielles Rose et Blanc
    ROSE_COMSAS = colors.HexColor('#E91E63')
    ROSE_DARK = colors.HexColor('#C2185B')
    ROSE_LIGHT = colors.HexColor('#FCE4EC')
    TEXT_DARK = colors.HexColor('#1A0A10')
    TEXT_MUTED = colors.HexColor('#6B7280')

    # Bandeau supérieur Rose COMSAS
    c.setFillColor(ROSE_COMSAS)
    c.rect(0, height - 3.5*mm, width, 3.5*mm, fill=1, stroke=0)
    
    # Liseré rose inférieur
    c.setFillColor(ROSE_DARK)
    c.rect(0, 0, width, 1.5*mm, fill=1, stroke=0)

    # 3. Logo et En-tête
    logo_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'comsas.png')
    if os.path.exists(logo_path):
        try:
            c.drawImage(logo_path, 3.5*mm, height - 13*mm, width=8.5*mm, height=8.5*mm, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass

    c.setFillColor(ROSE_DARK)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(13.5*mm, height - 8.5*mm, "COMPUTER SCIENCE ASSOCIATION")
    
    c.setFont("Helvetica", 5.5)
    c.setFillColor(TEXT_MUTED)
    c.drawString(13.5*mm, height - 11.5*mm, "Club Informatique de l'Université de Yaoundé 1")

    # Ligne de séparation fine rose
    c.setStrokeColor(ROSE_COMSAS)
    c.setLineWidth(0.6)
    c.line(3.5*mm, height - 14*mm, width - 3.5*mm, height - 14*mm)

    # 4. Photo du membre (Gauche)
    photo_x = 4*mm
    photo_y = 6*mm
    photo_w = 21*mm
    photo_h = 28*mm
    
    c.setFillColor(ROSE_LIGHT)
    c.rect(photo_x, photo_y, photo_w, photo_h, fill=1, stroke=0)
    c.setStrokeColor(ROSE_COMSAS)
    c.setLineWidth(0.8)
    c.rect(photo_x, photo_y, photo_w, photo_h, fill=0, stroke=1)

    if member.photo and hasattr(member.photo, 'path') and os.path.exists(member.photo.path):
        try:
            c.drawImage(member.photo.path, photo_x, photo_y, width=photo_w, height=photo_h, mask='auto', preserveAspectRatio=True, anchor='c')
        except Exception:
            c.setFont("Helvetica", 6)
            c.setFillColor(TEXT_MUTED)
            c.drawCentredString(photo_x + photo_w/2, photo_y + photo_h/2, "Photo")
    else:
        c.setFont("Helvetica-Bold", 6)
        c.setFillColor(ROSE_COMSAS)
        c.drawCentredString(photo_x + photo_w/2, photo_y + photo_h/2, "COMSAS")

    # 5. Informations personnelles (Centre)
    tx = 28*mm
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(ROSE_COMSAS)
    c.drawString(tx, height - 18.5*mm, "CARTE DE MEMBRE")

    # Nom et prénom du membre avec mise à l'échelle automatique
    nom_affiche = (member.nom_prenom or '').upper()
    qr_size = 11*mm
    qr_x = width - qr_size - 4*mm
    max_text_width = qr_x - tx - 2*mm
    nom_font_size = 9.0
    while nom_font_size > 6.0 and stringWidth(nom_affiche, "Helvetica-Bold", nom_font_size) > max_text_width:
        nom_font_size -= 0.5
    c.setFont("Helvetica-Bold", nom_font_size)
    c.setFillColor(TEXT_DARK)
    c.drawString(tx, height - 23*mm, nom_affiche)

    # Statut / Rôle
    status = "Membre Actif"
    if member.member_type == 'bureau' and getattr(member, 'poste_bureau', None):
        status = member.poste_bureau
    elif member.member_type == 'founder':
        status = "Membre Fondateur"

    role_font_size = 7.5
    while role_font_size > 5.5 and stringWidth(status, "Helvetica-Bold", role_font_size) > max_text_width:
        role_font_size -= 0.5
    c.setFont("Helvetica-Bold", role_font_size)
    c.setFillColor(ROSE_DARK)
    c.drawString(tx, height - 26.5*mm, status)

    # Coordonnées et Niveau académique
    c.setFont("Helvetica", 6.5)
    c.setFillColor(TEXT_DARK)
    c.drawString(tx, height - 30.5*mm, f"Matricule : {member.matricule or 'Non renseigné'}")
    
    niveau_nom = getattr(member, 'get_niveau_display', lambda: getattr(member, 'niveau', 'N/A'))() or getattr(member, 'promotion', 'N/A')
    c.drawString(tx, height - 34*mm, f"Niveau : {niveau_nom}")
    c.drawString(tx, height - 37.5*mm, f"Téléphone : {member.telephone or 'N/A'}")

    # 6. QR Code de vérification (Droite)
    profile_url = f"{getattr(settings, 'SITE_URL', 'https://comsas-uy1.com')}/membre/{member.id}"
    qr_size = 11*mm
    qr_x = width - qr_size - 4*mm
    qr_y = height - 26*mm

    qr = qrcode.QRCode(box_size=1, border=0)
    qr.add_data(profile_url)
    qr.make(fit=True)
    qimg = qr.make_image(fill_color="#C2185B", back_color="white")
    qb = BytesIO()
    qimg.save(qb)
    qb.seek(0)
    c.drawImage(ImageReader(qb), qr_x, qr_y, width=qr_size, height=qr_size)

    # 7. Signature et Cachet officiel du Président (En bas à droite)
    sig_center_x = width - 17*mm
    c.setFont("Helvetica-Bold", 6.2)
    c.setFillColor(TEXT_DARK)
    c.drawCentredString(sig_center_x, 11*mm, "Le Président du COMS.A.S")

    sig_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'signature.png')
    if os.path.exists(sig_path):
        try:
            c.drawImage(sig_path, sig_center_x - 11*mm, 2*mm, width=22*mm, height=9*mm, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass

    c.showPage()
    c.save()
    
    buffer.seek(0)
    return buffer

def send_member_card_email(member, pdf_buffer):
    """
    Envoie l'email de validation avec la carte de membre.
    """
    try:
        # Envoyer Email
        email_subject = "Votre adhésion au COMS.A.S est validée !"
        
        try:
             profile_url = f"{settings.SITE_URL}{reverse('member_profile', args=[member.id])}"
        except:
             profile_url = getattr(settings, 'SITE_URL', 'https://comsas-uy1.com') + f"/membre/{member.id}/"
             
        # Context for template
        context = {
            'member': member,
            'profile_url': profile_url,
            'site_url': getattr(settings, 'SITE_URL', 'https://comsas-uy1.com'),
        }
        
        # Render HTML
        from django.template.loader import render_to_string
        from django.utils.html import strip_tags
        from django.core.mail import EmailMultiAlternatives
        
        html_content = render_to_string('emails/member_card.html', context)
        text_content = strip_tags(html_content)

        email = EmailMultiAlternatives(
            email_subject,
            text_content,
            settings.DEFAULT_FROM_EMAIL,
            [member.email],
        )
        email.attach_alternative(html_content, "text/html")
        email.attach(f'carte_membre_{member.matricule or member.id}.pdf', pdf_buffer.getvalue(), 'application/pdf')
        
        email.send(fail_silently=False)
        return True
            
    except Exception as e:
        print(f"Erreur envoi email validation pour {member.nom_prenom}: {e}")
        return False


def render_ticket_pdf(event, participant_data):
    """
    Rendu graphique du Billet VIP officiel (Format Boarding Pass de prestige).
    Comprend une souche détachable avec encoches d'arrachage, logos UY1 et COMSAS,
    titre percutant, informations précises, consignes d'accès et QR code de sécurité.
    """
    from reportlab.lib.units import inch, mm
    
    buffer = BytesIO()
    ticket_width, ticket_height = 8.5 * inch, 3.4 * inch  # ~216mm x 86.4mm
    p = canvas.Canvas(buffer, pagesize=(ticket_width, ticket_height))

    # Palette
    C_NAVY_DARK = colors.HexColor('#0A1128')
    C_BLUE_ROYAL = colors.HexColor('#0052D4')
    C_BLUE_CYAN = colors.HexColor('#00D2FF')
    C_GOLD_MAIN = colors.HexColor('#D4AF37')
    C_GOLD_LIGHT = colors.HexColor('#F9D776')
    C_TEXT_NAVY = colors.HexColor('#0F172A')
    C_TEXT_MUTED = colors.HexColor('#64748B')
    C_BG_OFFWHITE = colors.HexColor('#F8FAFC')

    # 1. Fond général du billet
    p.setFillColor(colors.white)
    p.rect(0, 0, ticket_width, ticket_height, fill=1, stroke=0)

    # 2. Souche détachable à gauche (Stub)
    stub_width = 2.1 * inch
    p.setFillColor(C_NAVY_DARK)
    p.rect(0, 0, stub_width, ticket_height, fill=1, stroke=0)

    # Accent doré sur la tranche gauche
    p.setFillColor(C_GOLD_MAIN)
    p.rect(0, 0, 3 * mm, ticket_height, fill=1, stroke=0)

    # Motifs géométriques subtils sur la souche
    p.setStrokeColor(colors.HexColor('#1E293B'))
    p.setLineWidth(0.5)
    for i in range(8):
        p.line(8 * mm, 10 * mm + i * 8 * mm, stub_width - 8 * mm, 10 * mm + i * 8 * mm)

    # Code-barres décoratif vertical sur la souche (Partie basse)
    p.saveState()
    barcode_x = 9 * mm
    barcode_y = 11 * mm
    barcode_h = 13 * mm
    p.setFillColor(colors.white)
    bar_widths = [1.2, 0.6, 2.0, 0.8, 1.5, 0.5, 1.8, 0.7, 2.2, 0.6, 1.0, 1.6, 0.5, 1.4, 0.9, 2.1, 0.6, 1.1]
    cur_bx = barcode_x
    for bw in bar_widths:
        p.rect(cur_bx, barcode_y, bw, barcode_h, fill=1, stroke=0)
        cur_bx += bw + 1.2 * mm
    p.restoreState()

    # ID court sous le code-barres
    p.setFont("Helvetica", 6.5)
    p.setFillColor(colors.HexColor('#94A3B8'))
    uuid_str = str(participant_data.get('uuid', 'TICKET-2026'))
    p.drawCentredString(stub_width / 2 + 1 * mm, 5 * mm, f"N° {uuid_str[:15]}")

    # Texte pivoté à 90° sur la souche (Partie haute)
    p.saveState()
    p.translate(stub_width / 2 + 2.5 * mm, ticket_height * 0.62)
    p.rotate(90)
    p.setFillColor(colors.white)
    p.setFont("Helvetica-Bold", 10.5)
    p.drawCentredString(0, 0, "BILLET D'ACCÈS • PASS VIP")
    p.setFont("Helvetica-Bold", 8.5)
    p.setFillColor(C_GOLD_LIGHT)
    date_formatted = event.date_event.strftime('%d.%m.%Y • %H:%M') if getattr(event, 'date_event', None) else "DATE À DÉFINIR"
    p.drawCentredString(0, -4.2 * mm, date_formatted)
    p.restoreState()

    # Ligne de perforation (tirets) et encoches de découpe
    p.setStrokeColor(colors.HexColor('#CBD5E1'))
    p.setLineWidth(1)
    p.setDash(3, 3)
    p.line(stub_width, 0, stub_width, ticket_height)
    p.setDash()  # reset dash

    # Encoches semi-circulaires d'arrachage au haut et au bas de la ligne de découpe
    p.setFillColor(colors.white)
    p.circle(stub_width, ticket_height, 4 * mm, fill=1, stroke=0)
    p.circle(stub_width, 0, 4 * mm, fill=1, stroke=0)
    p.setStrokeColor(colors.HexColor('#E2E8F0'))
    p.setLineWidth(0.6)
    p.circle(stub_width, ticket_height, 4 * mm, fill=0, stroke=1)
    p.circle(stub_width, 0, 4 * mm, fill=0, stroke=1)

    # 3. Corps Principal du Billet (Main Content)
    main_x = stub_width + 8 * mm
    main_top = ticket_height - 8 * mm

    # Logos : UY1 EN PREMIER et Agrandit, puis COMSAS
    uy1_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'uy1.png')
    comsas_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'comsas.png')
    
    logo_size = 13 * mm
    if os.path.exists(uy1_path):
        try:
            p.drawImage(ImageReader(uy1_path), main_x, main_top - logo_size + 1 * mm, width=logo_size, height=logo_size, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass

    if os.path.exists(comsas_path):
        try:
            p.drawImage(ImageReader(comsas_path), main_x + logo_size + 3 * mm, main_top - logo_size + 1 * mm, width=logo_size, height=logo_size, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass

    # Titre institutionnel
    inst_x = main_x + logo_size * 2 + 6 * mm
    p.setFont("Helvetica-Bold", 8)
    p.setFillColor(C_TEXT_NAVY)
    p.drawString(inst_x, main_top - 3 * mm, "UNIVERSITÉ DE YAOUNDÉ 1 • FACULTÉ DES SCIENCES")
    p.setFont("Helvetica", 6.8)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(inst_x, main_top - 7 * mm, "Département d'Informatique • Computer Science Association (COMSAS)")

    # Badge Pilule "OFFICIEL" ou "NON PAYÉ" en haut à droite
    pill_w = 34 * mm
    pill_h = 5.5 * mm
    pill_rx = ticket_width - pill_w - 7 * mm
    pill_ry = main_top - 6 * mm
    
    is_paid = participant_data.get('is_paid', True)
    pay_later = participant_data.get('pay_later', False) or (not is_paid)

    if not is_paid:
        p.setFillColor(colors.HexColor('#DC2626'))
        p.roundRect(pill_rx, pill_ry, pill_w, pill_h, 2 * mm, fill=1, stroke=0)
        p.setFont("Helvetica-Bold", 6.5)
        p.setFillColor(colors.white)
        p.drawCentredString(pill_rx + pill_w / 2, pill_ry + 1.6 * mm, "BILLET NON PAYÉ")
    else:
        p.setFillColor(C_BLUE_ROYAL)
        p.roundRect(pill_rx, pill_ry, pill_w, pill_h, 2 * mm, fill=1, stroke=0)
        p.setFont("Helvetica-Bold", 6.5)
        p.setFillColor(colors.white)
        p.drawCentredString(pill_rx + pill_w / 2, pill_ry + 1.6 * mm, "BILLET OFFICIEL D'ACCÈS")

    # Filet fin de séparation sous l'en-tête
    sep_y = main_top - logo_size - 2 * mm
    p.setStrokeColor(colors.HexColor('#E2E8F0'))
    p.setLineWidth(0.8)
    p.line(main_x, sep_y, ticket_width - 7 * mm, sep_y)

    # 4. Titre de l'événement (En grand)
    event_title = getattr(event, 'title_fr', "Événement Officiel").upper()
    p.setFont("Helvetica-Bold", 12.5)
    p.setFillColor(C_BLUE_ROYAL)
    
    # Adaptation du titre si long
    max_title_w = ticket_width - main_x - 38 * mm
    if stringWidth(event_title, "Helvetica-Bold", 12.5) > max_title_w:
        p.setFont("Helvetica-Bold", 10.5)
    
    p.drawString(main_x, sep_y - 6 * mm, event_title)

    # 5. Détails du Participant & Événement (Grille élégante)
    details_y = sep_y - 12 * mm

    # Nom du Participant
    p.setFont("Helvetica-Bold", 7.5)
    p.setFillColor(C_GOLD_MAIN)
    p.drawString(main_x, details_y, "PARTICIPANT")
    
    p.setFont("Helvetica-Bold", 11)
    p.setFillColor(C_TEXT_NAVY)
    nom_part = participant_data.get('nom_prenom', 'Patrice Nguekam Dassi').upper()
    p.drawString(main_x, details_y - 4.5 * mm, nom_part)

    # Date et Lieu
    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, details_y - 10.5 * mm, "DATE & HEURE :")
    p.setFont("Helvetica-Bold", 8)
    p.setFillColor(C_TEXT_NAVY)
    date_val = _format_french_datetime(event.date_event) if getattr(event, 'date_event', None) else "À confirmer"
    p.drawString(main_x + 24 * mm, details_y - 10.5 * mm, date_val)

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, details_y - 15.5 * mm, "LIEU / SALLE :")
    p.setFont("Helvetica-Bold", 8)
    p.setFillColor(C_TEXT_NAVY)
    loc_val = getattr(event, 'location', 'Campus UY1') or "Campus Universitaire de Yaoundé 1"
    p.drawString(main_x + 24 * mm, details_y - 15.5 * mm, loc_val[:48])

    # Consigne personnalisable (ticket_note) ou Avertissement Non Payé
    if not is_paid:
        ticket_note = "Non payé, veuillez contacter le comité d'organisation afin de payer votre billet avant la date."
        p.setFont("Helvetica-Bold", 6.8)
        p.setFillColor(colors.HexColor('#DC2626'))
        p.drawString(main_x, 6 * mm, ticket_note[:110])
    else:
        ticket_note = getattr(event, 'ticket_note', '') or "Billet officiel d'accès - Présentez ce ticket et votre pièce d'identité à l'entrée."
        p.setFont("Helvetica-Oblique", 6.2)
        p.setFillColor(C_TEXT_MUTED)
        p.drawString(main_x, 6 * mm, ticket_note[:90])

    # 6. QR Code de Sécurité & Validation à droite
    qr_s = 25 * mm
    qx = ticket_width - qr_s - 7 * mm
    qy = 12 * mm

    verify_url = participant_data.get('verify_url') or f"{getattr(settings, 'SITE_URL', 'https://comsas-uy1.com')}/verify/{uuid_str}"

    qr = qrcode.QRCode(box_size=6, border=0)
    qr.add_data(verify_url)
    qr.make(fit=True)
    qr_buf = BytesIO()
    qr.make_image(fill_color="#0A1128", back_color="white").save(qr_buf, 'PNG')
    qr_buf.seek(0)

    # Cadre fin autour du QR
    p.setStrokeColor(colors.HexColor('#E2E8F0'))
    p.setLineWidth(0.6)
    p.rect(qx - 1.5 * mm, qy - 1.5 * mm, qr_s + 3 * mm, qr_s + 3 * mm, fill=0, stroke=1)
    
    p.drawImage(ImageReader(qr_buf), qx, qy, width=qr_s, height=qr_s)

    p.setFont("Helvetica-Bold", 5.5)
    p.setFillColor(C_BLUE_ROYAL)
    p.drawCentredString(qx + qr_s / 2, qy - 4.5 * mm, "SCAN POUR ACCÈS EN SALLE")

    # Bordure générale extérieure fine
    p.setStrokeColor(colors.HexColor('#CBD5E1'))
    p.setLineWidth(0.8)
    p.rect(1 * mm, 1 * mm, ticket_width - 2 * mm, ticket_height - 2 * mm, fill=0, stroke=1)

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer


def generate_ticket(registration):
    """
    Génère et sauvegarde le billet officiel pour une inscription.
    """
    event = registration.event
    verify_url = f"{getattr(settings, 'SITE_URL', 'https://comsas-uy1.com')}{reverse('ticket_verify', kwargs={'uuid': registration.uuid})}"

    # Sauvegarde du QR code image pour le modèle
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(verify_url)
    qr.make(fit=True)
    blob = BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(blob, 'PNG')
    if registration.qr_code:
        try:
            registration.qr_code.delete(save=False)
        except Exception:
            pass
    registration.qr_code.save(f'qr_{registration.uuid}.png', File(blob), save=False)

    is_paid = getattr(registration, 'is_paid', True)
    pay_later = getattr(registration, 'pay_later', False) or (not is_paid)

    participant_data = {
        'nom_prenom': registration.nom_prenom,
        'promotion': getattr(registration, 'promotion', ''),
        'uuid': registration.uuid,
        'verify_url': verify_url,
        'is_paid': is_paid,
        'pay_later': pay_later,
    }

    buffer = render_ticket_pdf(event, participant_data)
    
    if registration.ticket_pdf:
        try:
            registration.ticket_pdf.delete(save=False)
        except Exception:
            pass

    registration.ticket_pdf.save(f'ticket_{registration.uuid}.pdf', File(buffer), save=True)
    return registration.ticket_pdf.url


def _format_french_date(d, include_weekday=True):
    """Formate une date ou datetime en français sans dépendre de la locale système."""
    if not d:
        return "Samedi 19 décembre 2026"
    days = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
    months = [
        '', 'janvier', 'février', 'mars', 'avril', 'mai', 'juin',
        'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'
    ]
    day_prefix = f"{days[d.weekday()]} " if include_weekday else ""
    return f"{day_prefix}{d.day} {months[d.month]} {d.year}"


def _format_french_datetime(dt):
    """Formate un datetime en français (ex: 19 décembre 2026 à 18h00)."""
    if not dt:
        return "À confirmer"
    date_part = _format_french_date(dt, include_weekday=False)
    if hasattr(dt, 'hour'):
        return f"{date_part} à {dt.strftime('%Hh%M')}"
    return date_part


def _get_gala_event_date():
    """Retourne la vraie date de la Soirée de Parrainage & Gala COFESTI (19 décembre 2026 par défaut)."""
    from datetime import date
    try:
        from .models import CofestiEdition
        edition = CofestiEdition.objects.filter(is_active=True).order_by('-year').first()
        if edition and edition.end_date:
            return edition.end_date
    except Exception:
        pass
    return date(2026, 12, 19)


def render_gala_pass_pdf(participant, verify_url):
    """
    Génère un Pass VIP Prestige sur mesure pour la Soirée de Parrainage & Grand Gala COFESTI 2026.
    Palette Gala Prestige : Velours Bordeaux (#1D0712), Rose COM.S.AS (#E91E63), Or Champagne (#D4AF37) et Blanc Ivoire.
    Format : 210mm x 92mm (Invitation Gala Paysage).
    """
    from PIL import Image as PILImage, ImageOps
    from reportlab.lib.units import mm

    buffer = BytesIO()
    ticket_width = 210 * mm
    ticket_height = 92 * mm
    p = canvas.Canvas(buffer, pagesize=(ticket_width, ticket_height))

    # Palette Gala Prestige
    C_VELVET_DARK = colors.HexColor('#1D0712')
    C_VELVET_MID = colors.HexColor('#350B20')
    C_ROSE = colors.HexColor('#E91E63')
    C_ROSE_DARK = colors.HexColor('#AD1457')
    C_ROSE_BG = colors.HexColor('#FDF4F7')
    C_ROSE_WM = colors.HexColor('#FCF2F6')
    C_GOLD = colors.HexColor('#C9A227')
    C_GOLD_LIGHT = colors.HexColor('#F3D27A')
    C_GOLD_DARK = colors.HexColor('#9C7612')
    C_TEXT_DARK = colors.HexColor('#1A0A10')
    C_TEXT_MUTED = colors.HexColor('#6B4C59')
    C_IVORY = colors.HexColor('#FFFDFD')
    C_RED = colors.HexColor('#C62828')
    C_RED_BG = colors.HexColor('#FEF2F2')

    # Métadonnées du participant
    is_mentor = hasattr(participant, 'profession')
    mentor_role = getattr(participant, 'role', 'parrain') if is_mentor else 'filleul'
    if is_mentor:
        role_short = "CO-PARRAIN" if mentor_role == 'co_parrain' else "PARRAIN"
        role_display = "Co-parrain" if mentor_role == 'co_parrain' else "Parrain"
        amount_display = "GRATUIT (0 FCFA)"
    else:
        role_short = "FILLEUL"
        role_display = "Filleul"
        amt = int(getattr(participant, 'amount', 5000) or 5000)
        amount_display = f"{amt:,} FCFA".replace(',', ' ')

    is_paid = bool(getattr(participant, 'is_paid', False))
    full_name = f"{getattr(participant, 'first_name', '')} {getattr(participant, 'last_name', '')}".strip().upper() or "INVITÉ OFFICIEL"
    level_str = getattr(participant, 'level', '') or ''
    filiere_str = (getattr(participant, 'filiere_option', '') or 'Informatique UY1').strip()
    if len(filiere_str) > 42:
        filiere_str = filiere_str[:39] + "..."
    uuid_str = str(getattr(participant, 'uuid', 'COFESTI-2026')).upper()
    short_code = uuid_str.replace('-', '')[:10]

    # Vraie date officielle de la soirée de Gala (Samedi 19 décembre 2026 • 18h00 - 22h00)
    gala_date = _get_gala_event_date()
    gala_date_long = _format_french_date(gala_date, include_weekday=True)
    gala_date_short = gala_date.strftime('%d.%m.%Y')
    gala_time_str = "18h00 - 22h00"
    gala_location = "Restaurant Universitaire N° 2, Campus UY1"

    stub_width = 45 * mm

    # 1. Fond Ivoire global
    p.setFillColor(C_IVORY)
    p.rect(0, 0, ticket_width, ticket_height, fill=1, stroke=0)

    # Filigrane discret dans la zone principale
    p.saveState()
    p.translate(stub_width + (ticket_width - stub_width) / 2, ticket_height / 2)
    p.rotate(12)
    p.setFont("Helvetica-Bold", 34)
    p.setFillColor(C_ROSE_WM)
    p.drawCentredString(0, -4 * mm, "COFESTI 2026")
    p.restoreState()

    # 2. Souche VIP Velours Bordeaux à gauche (0 -> 45mm)
    p.setFillColor(C_VELVET_DARK)
    p.rect(0, 0, stub_width, ticket_height, fill=1, stroke=0)

    # Halo bordeaux subtil en haut de souche
    p.setFillColor(C_VELVET_MID)
    p.rect(3.5 * mm, ticket_height - 34 * mm, stub_width - 4.5 * mm, 34 * mm, fill=1, stroke=0)

    # Bande verticale Rose Officiel COM.S.AS sur l'extrême gauche
    p.setFillColor(C_ROSE)
    p.rect(0, 0, 3.5 * mm, ticket_height, fill=1, stroke=0)

    # Filet vertical doré intérieur droit de la souche
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.9)
    p.line(stub_width - 1.2 * mm, 3 * mm, stub_width - 1.2 * mm, ticket_height - 3 * mm)

    stub_cx = (stub_width + 3.5 * mm) / 2 - 0.5 * mm

    # Contenu structuré & horizontal de la souche (propre et lisible)
    # Losange doré décoratif en haut
    p.saveState()
    p.setFillColor(C_GOLD_LIGHT)
    dy_star = ticket_height - 7.5 * mm
    star_path = p.beginPath()
    star_path.moveTo(stub_cx, dy_star + 2.2 * mm)
    star_path.lineTo(stub_cx + 2.2 * mm, dy_star)
    star_path.lineTo(stub_cx, dy_star - 2.2 * mm)
    star_path.lineTo(stub_cx - 2.2 * mm, dy_star)
    star_path.close()
    p.drawPath(star_path, fill=1, stroke=0)
    p.restoreState()

    p.setFont("Helvetica-Bold", 8.5)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, ticket_height - 14.5 * mm, "COFESTI 2026")

    p.setFont("Helvetica-Bold", 10.5)
    p.setFillColor(colors.white)
    p.drawCentredString(stub_cx, ticket_height - 20 * mm, "GRAND GALA")

    # Filet or séparateur souche
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.6)
    p.line(stub_cx - 12 * mm, ticket_height - 23.5 * mm, stub_cx + 12 * mm, ticket_height - 23.5 * mm)

    # Pilule Rôle sur la souche
    rp_w = 30 * mm
    rp_h = 6 * mm
    p.setFillColor(C_ROSE)
    p.roundRect(stub_cx - rp_w / 2, ticket_height - 32.5 * mm, rp_w, rp_h, 2.5 * mm, fill=1, stroke=0)
    p.setFont("Helvetica-Bold", 7.8)
    p.setFillColor(colors.white)
    p.drawCentredString(stub_cx, ticket_height - 30.5 * mm, f"PASS {role_short}")

    # Date & Heure sur la souche (JAMAIS minuit !)
    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, 49 * mm, "DATE DU GALA")

    p.setFont("Helvetica-Bold", 9.2)
    p.setFillColor(colors.white)
    p.drawCentredString(stub_cx, 44 * mm, gala_date_short)

    p.setFont("Helvetica-Bold", 9.5)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, 38.5 * mm, "18H00 - 22H00")

    p.setFont("Helvetica", 6.5)
    p.setFillColor(colors.HexColor('#E5CAD5'))
    p.drawCentredString(stub_cx, 33.5 * mm, "RESTAURANT U N° 2")
    p.drawCentredString(stub_cx, 30 * mm, "CAMPUS UY1, YAOUNDÉ")

    # Code-barres décoratif net en bas de souche
    p.saveState()
    bar_widths = [1.0, 0.5, 1.7, 0.7, 1.2, 0.5, 1.6, 0.6, 1.9, 0.5, 0.9, 1.4, 0.5, 1.2, 0.8, 1.6]
    total_bw = sum(bar_widths) + (len(bar_widths) - 1) * 0.9 * mm
    cur_bx = stub_cx - total_bw / 2
    barcode_y = 12 * mm
    barcode_h = 11.5 * mm
    p.setFillColor(colors.white)
    for idx, bw in enumerate(bar_widths):
        p.setFillColor(C_GOLD_LIGHT if idx % 5 == 0 else colors.white)
        p.rect(cur_bx, barcode_y, bw, barcode_h, fill=1, stroke=0)
        cur_bx += bw + 0.9 * mm
    p.restoreState()

    p.setFont("Helvetica-Bold", 6.2)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, 7 * mm, f"N° {short_code}")

    # Ligne de perforation & encoches semi-circulaires
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.8)
    p.setDash(2.5, 2.5)
    p.line(stub_width, 4 * mm, stub_width, ticket_height - 4 * mm)
    p.setDash()

    p.setFillColor(colors.white)
    p.circle(stub_width, ticket_height, 2.5 * mm, fill=1, stroke=0)
    p.circle(stub_width, 0, 2.5 * mm, fill=1, stroke=0)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.7)
    p.circle(stub_width, ticket_height, 2.5 * mm, fill=0, stroke=1)
    p.circle(stub_width, 0, 2.5 * mm, fill=0, stroke=1)

    # Double cadre raffiné sur la partie principale (droite)
    p.setStrokeColor(C_ROSE)
    p.setLineWidth(1.1)
    p.rect(stub_width + 3 * mm, 2 * mm, ticket_width - stub_width - 5 * mm, ticket_height - 4 * mm, fill=0, stroke=1)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.6)
    p.rect(stub_width + 4.3 * mm, 3.3 * mm, ticket_width - stub_width - 7.6 * mm, ticket_height - 6.6 * mm, fill=0, stroke=1)

    # 3. En-tête Institutionnel (y: 73mm -> 86mm)
    main_x = stub_width + 7.5 * mm
    right_edge = ticket_width - 7 * mm
    header_top = ticket_height - 6.5 * mm

    uy1_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'uy1.png')
    comsas_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'comsas.png')

    logo_s = 11.5 * mm
    if os.path.exists(uy1_path):
        try:
            p.drawImage(ImageReader(uy1_path), main_x, header_top - logo_s, width=logo_s, height=logo_s, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass
    if os.path.exists(comsas_path):
        try:
            p.drawImage(ImageReader(comsas_path), main_x + logo_s + 2.5 * mm, header_top - logo_s, width=logo_s, height=logo_s, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass

    inst_x = main_x + logo_s * 2 + 5.5 * mm
    p.setFont("Helvetica-Bold", 7.6)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(inst_x, header_top - 4 * mm, "UNIVERSITÉ DE YAOUNDÉ I • FACULTÉ DES SCIENCES")
    p.setFont("Helvetica", 6.8)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(inst_x, header_top - 8.2 * mm, "Département d'Informatique • Computer Science Association (COM.S.AS)")

    # Pilule Statut en haut à droite
    pill_w = 39 * mm
    pill_h = 6 * mm
    pill_x = right_edge - pill_w
    pill_y = header_top - 8.2 * mm

    if not is_paid:
        p.setFillColor(C_RED)
        p.roundRect(pill_x, pill_y, pill_w, pill_h, 2.5 * mm, fill=1, stroke=0)
        p.setFont("Helvetica-Bold", 6.8)
        p.setFillColor(colors.white)
        p.drawCentredString(pill_x + pill_w / 2, pill_y + 1.9 * mm, "BILLET NON PAYÉ")
    else:
        p.setFillColor(C_ROSE)
        p.setStrokeColor(C_GOLD_LIGHT)
        p.setLineWidth(0.7)
        p.roundRect(pill_x, pill_y, pill_w, pill_h, 2.5 * mm, fill=1, stroke=1)
        p.setFont("Helvetica-Bold", 6.8)
        p.setFillColor(colors.white)
        status_label = "PASS GRATUIT VALIDÉ" if is_mentor else "PASS VIP CONFIRMÉ"
        p.drawCentredString(pill_x + pill_w / 2, pill_y + 1.9 * mm, status_label)

    # Filet doré sous en-tête
    sep_y = header_top - logo_s - 2 * mm
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.7)
    p.line(main_x, sep_y, right_edge, sep_y)

    # 4. Grand Titre Gala (y: 56mm -> 70mm)
    p.setFont("Helvetica-Bold", 6.8)
    p.setFillColor(C_GOLD_DARK)
    p.drawString(main_x, sep_y - 4.2 * mm, "INVITATION OFFICIELLE • SOIRÉE DE CLÔTURE COFESTI 2026")

    p.setFont("Helvetica-Bold", 13.5)
    p.setFillColor(C_ROSE_DARK)
    p.drawString(main_x, sep_y - 10 * mm, "SOIRÉE DE PARRAINAGE & GRAND GALA")

    # 5. Zone Centrale à 3 Colonnes Régulières (y: 17mm -> 56mm)
    body_top = sep_y - 14.5 * mm

    # Colonne 1 : Portrait officiel du participant (22mm x 28mm) avec cadre doré
    photo_x = main_x
    photo_w = 22 * mm
    photo_h = 28 * mm
    photo_y = body_top - photo_h - 1 * mm

    drew_photo = False
    photo_field = getattr(participant, 'photo', None)
    if photo_field:
        try:
            photo_path = photo_field.path
            if photo_path and os.path.exists(photo_path):
                with PILImage.open(photo_path) as im:
                    im = ImageOps.exif_transpose(im).convert('RGB')
                    im = ImageOps.fit(im, (330, 420), method=PILImage.Resampling.LANCZOS)
                    pbuf = BytesIO()
                    im.save(pbuf, format='JPEG', quality=90)
                    pbuf.seek(0)
                    p.drawImage(ImageReader(pbuf), photo_x, photo_y, width=photo_w, height=photo_h)
                    drew_photo = True
        except Exception:
            drew_photo = False

    if not drew_photo:
        # Médaillon monogramme élégant si pas de photo
        p.setFillColor(C_VELVET_DARK)
        p.roundRect(photo_x, photo_y, photo_w, photo_h, 2 * mm, fill=1, stroke=0)
        initials = "".join([w[0] for w in full_name.split()[:2] if w]).upper() or "VIP"
        p.setFont("Helvetica-Bold", 16)
        p.setFillColor(C_GOLD_LIGHT)
        p.drawCentredString(photo_x + photo_w / 2, photo_y + photo_h / 2 - 2 * mm, initials)
        p.setFont("Helvetica-Bold", 5.8)
        p.setFillColor(colors.white)
        p.drawCentredString(photo_x + photo_w / 2, photo_y + 4 * mm, role_short)

    # Bordure dorée autour du portrait
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(1.0)
    p.rect(photo_x - 0.6 * mm, photo_y - 0.6 * mm, photo_w + 1.2 * mm, photo_h + 1.2 * mm, fill=0, stroke=1)

    # Colonne 2 : Détails parfaitement alignés (x = 78mm -> 166mm)
    info_x = photo_x + photo_w + 5 * mm
    val_x = info_x + 21 * mm

    p.setFont("Helvetica-Bold", 6.5)
    p.setFillColor(C_GOLD_DARK)
    p.drawString(info_x, body_top - 2 * mm, f"INVITÉ(E) OFFICIEL(LE)  •  {role_display.upper()} ({amount_display})")

    name_font_size = 11.2
    max_name_w = 87 * mm
    display_name = full_name
    while stringWidth(display_name, "Helvetica-Bold", name_font_size) > max_name_w and name_font_size > 8.5:
        name_font_size -= 0.5
    p.setFont("Helvetica-Bold", name_font_size)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(info_x, body_top - 7.5 * mm, display_name)

    sub_meta = f"{level_str} • {filiere_str}" if level_str else filiere_str
    p.setFont("Helvetica", 7.2)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(info_x, body_top - 11.5 * mm, sub_meta[:54])

    # Ligne séparatrice fine sous identité
    p.setStrokeColor(colors.HexColor('#F1DCE4'))
    p.setLineWidth(0.5)
    p.line(info_x, body_top - 14 * mm, info_x + 86 * mm, body_top - 14 * mm)

    # Grille Date / Heure / Lieu / Dress code (parfaitement régulière)
    row_y = body_top - 18.8 * mm
    row_step = 5.2 * mm

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(info_x, row_y, "DATE :")
    p.setFont("Helvetica-Bold", 8.6)
    p.setFillColor(C_ROSE_DARK)
    p.drawString(val_x, row_y, gala_date_long)

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(info_x, row_y - row_step, "HORAIRE :")
    p.setFont("Helvetica-Bold", 8.4)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(val_x, row_y - row_step, f"{gala_time_str} (Accueil dès 18h00)")

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(info_x, row_y - row_step * 2, "LIEU :")
    p.setFont("Helvetica-Bold", 8)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(val_x, row_y - row_step * 2, gala_location)

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(info_x, row_y - row_step * 3, "PROGRAMME :")
    p.setFont("Helvetica", 7.2)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(val_x, row_y - row_step * 3, "Parrainage, Buffet Gala & Couronnement Miss/Master")

    # Colonne 3 : QR Code de validation à droite (28mm x 28mm)
    qr_s = 27 * mm
    qx = right_edge - qr_s - 1.5 * mm
    qy = body_top - qr_s - 1 * mm

    qr = qrcode.QRCode(box_size=6, border=0)
    qr.add_data(verify_url)
    qr.make(fit=True)
    qr_buf = BytesIO()
    qr.make_image(fill_color="#1D0712", back_color="white").save(qr_buf, 'PNG')
    qr_buf.seek(0)

    p.setFillColor(colors.white)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.9)
    p.roundRect(qx - 1.8 * mm, qy - 1.8 * mm, qr_s + 3.6 * mm, qr_s + 3.6 * mm, 2 * mm, fill=1, stroke=1)
    p.drawImage(ImageReader(qr_buf), qx, qy, width=qr_s, height=qr_s)

    p.setFont("Helvetica-Bold", 5.8)
    p.setFillColor(C_ROSE_DARK)
    p.drawCentredString(qx + qr_s / 2, qy - 5 * mm, "SCANNER À L'ENTRÉE")

    # 6. Bandeau Pied de Billet (y: 5.5mm -> 13mm)
    footer_h = 7.2 * mm
    footer_y = 5.5 * mm
    footer_w = right_edge - main_x

    if not is_paid:
        p.setFillColor(C_RED_BG)
        p.setStrokeColor(C_RED)
        p.setLineWidth(0.7)
        p.roundRect(main_x, footer_y, footer_w, footer_h, 2 * mm, fill=1, stroke=1)
        unpaid_msg = f"NON PAYÉ : Veuillez contacter le comité d'organisation pour régler votre billet ({amount_display}) avant le {gala_date_long}."
        fs = 6.6
        while stringWidth(unpaid_msg, "Helvetica-Bold", fs) > (footer_w - 8 * mm) and fs > 5.0:
            fs -= 0.2
        p.setFont("Helvetica-Bold", fs)
        p.setFillColor(C_RED)
        p.drawCentredString(main_x + footer_w / 2, footer_y + 2.4 * mm, unpaid_msg)
    else:
        p.setFillColor(C_ROSE_BG)
        p.setStrokeColor(C_GOLD)
        p.setLineWidth(0.6)
        p.roundRect(main_x, footer_y, footer_w, footer_h, 2 * mm, fill=1, stroke=1)
        paid_msg = "Pass nominatif officiel COM.S.AS • Tenue de soirée recommandée • Présentez ce billet (PDF ou imprimé) à l'entrée."
        fs = 6.8
        while stringWidth(paid_msg, "Helvetica-Bold", fs) > (footer_w - 8 * mm) and fs > 5.0:
            fs -= 0.2
        p.setFont("Helvetica-Bold", fs)
        p.setFillColor(C_TEXT_MUTED)
        p.drawCentredString(main_x + footer_w / 2, footer_y + 2.4 * mm, paid_msg)

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer


def generate_sponsorship_pass(participant):
    """
    Génère et sauvegarde le Pass VIP Prestige officiel pour la Soirée de Parrainage & Gala COFESTI 2026
    (Parrain, Co-parrain ou Filleul) avec la vraie date (Samedi 19 décembre 2026, 18h00 - 22h00).
    """
    verify_url = f"{getattr(settings, 'SITE_URL', 'https://www.comsas-uy1.com')}{reverse('ticket_verify', kwargs={'uuid': participant.uuid})}"

    # Sauvegarde du QR code image pour le modèle
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(verify_url)
    qr.make(fit=True)
    blob = BytesIO()
    qr.make_image(fill_color="#1D0712", back_color="white").save(blob, 'PNG')
    if participant.qr_code:
        try:
            participant.qr_code.delete(save=False)
        except Exception:
            pass
    participant.qr_code.save(f'qr_pass_{participant.uuid}.png', File(blob), save=False)

    buffer = render_gala_pass_pdf(participant, verify_url)

    if participant.ticket_pdf:
        try:
            participant.ticket_pdf.delete(save=False)
        except Exception:
            pass

    participant.ticket_pdf.save(f'pass_{participant.uuid}.pdf', File(buffer), save=True)
    return participant.ticket_pdf.url


def generate_preview_ticket(event):
    """
    Génère un billet PDF de démonstration pour la prévisualisation dans l'admin.
    """
    participant_data = {
        'nom_prenom': 'Patrice Nguekam Dassi',
        'promotion': 'Master 1 Génie Logiciel',
        'uuid': 'PREVIEW-TICKET-2026',
        'verify_url': f"{getattr(settings, 'SITE_URL', 'https://comsas-uy1.com')}/verify/preview",
    }
    return render_ticket_pdf(event, participant_data)


def make_qr_data_uri(data_text, fill_color="#1D0712"):
    """Génère un QR code PNG encodé en data URI base64 pour affichage instantané à l'écran."""
    import base64
    qr = qrcode.QRCode(version=1, box_size=6, border=2)
    qr.add_data(data_text)
    qr.make(fit=True)
    buf = BytesIO()
    qr.make_image(fill_color=fill_color, back_color="white").save(buf, 'PNG')
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f"data:image/png;base64,{b64}"


def send_cofesti_ticket_email(
    to_email,
    subject,
    participant_name,
    event_title,
    date_str,
    location_str,
    ticket_code,
    is_paid,
    amount_str,
    pdf_bytes,
    pdf_filename,
    pass_url="",
    async_send=True,
):
    """
    Envoie directement une copie du billet COFESTI en PDF par e-mail (HTML + texte + pièce jointe PDF).
    Exécuté en arrière-plan par défaut pour ne jamais ralentir la réponse utilisateur.
    """
    if not to_email or '@' not in str(to_email):
        return False

    from django.core.mail import EmailMultiAlternatives
    import threading
    import logging

    logger = logging.getLogger(__name__)
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'COMS.A.S <comsas@univ-yaounde1.cm>')

    if is_paid:
        status_badge_html = '<span style="display:inline-block;background:#10b981;color:#fff;padding:6px 14px;border-radius:50px;font-weight:700;font-size:12px;">PASS VALIDÉ</span>'
        status_note_html = "Votre billet officiel est joint à cet e-mail au format PDF. Présentez-le (sur téléphone ou imprimé) au contrôle d'accès."
        status_note_txt = "Votre billet officiel est joint à cet e-mail au format PDF. Présentez-le au contrôle d'accès."
    else:
        status_badge_html = '<span style="display:inline-block;background:#dc2626;color:#fff;padding:6px 14px;border-radius:50px;font-weight:700;font-size:12px;">NON PAYÉ • PAYER PLUS TARD</span>'
        status_note_html = (
            f"<strong style='color:#b91c1c;'>Rappel important :</strong> Billet non payé ({amount_str}). "
            "Veuillez contacter le comité d'organisation COM.S.AS afin de régler votre billet avant la date de l'événement."
        )
        status_note_txt = (
            f"Rappel important : Billet non payé ({amount_str}). "
            "Veuillez contacter le comité d'organisation COM.S.AS afin de régler votre billet avant la date de l'événement."
        )

    btn_html = ""
    if pass_url:
        btn_html = f"""
        <div style="text-align:center;margin:24px 0 12px;">
            <a href="{pass_url}" style="display:inline-block;background:linear-gradient(135deg,#E91E63,#f06292);color:#ffffff;text-decoration:none;font-weight:700;padding:12px 28px;border-radius:50px;font-size:14px;">
                Ouvrir &amp; Télécharger mon Billet
            </a>
        </div>
        """

    html_body = f"""<!DOCTYPE html>
<html lang="fr">
<body style="margin:0;padding:24px;background:#fdf5f8;font-family:Arial,Helvetica,sans-serif;color:#1a0a10;">
    <div style="max-width:600px;margin:0 auto;background:#ffffff;border-radius:20px;overflow:hidden;border:1px solid rgba(233,30,99,0.2);box-shadow:0 10px 30px rgba(233,30,99,0.1);">
        <div style="background:linear-gradient(135deg,#1d0712 0%,#350b20 60%,#E91E63 100%);padding:28px 24px;text-align:center;color:#ffffff;">
            <div style="font-size:11px;letter-spacing:2px;color:#f3d27a;font-weight:700;text-transform:uppercase;">COM.S.AS • UNIVERSITÉ DE YAOUNDÉ I</div>
            <h1 style="margin:8px 0 6px;font-size:22px;color:#ffffff;">{event_title}</h1>
            <div style="margin-top:10px;">{status_badge_html}</div>
        </div>
        <div style="padding:28px 24px;">
            <p style="margin-top:0;font-size:15px;">Bonjour <strong>{participant_name}</strong>,</p>
            <p style="font-size:14px;line-height:1.6;color:#4a303b;">Votre inscription est bien enregistrée ! Vous trouverez votre <strong>billet officiel en pièce jointe (PDF)</strong>.</p>
            <div style="background:#fdf5f8;border:1px solid rgba(233,30,99,0.2);border-radius:14px;padding:16px 18px;margin:18px 0;">
                <div style="font-size:13px;margin-bottom:6px;"><strong>Code Billet :</strong> <span style="color:#E91E63;font-family:monospace;">{ticket_code}</span></div>
                <div style="font-size:13px;margin-bottom:6px;"><strong>Date &amp; Horaire :</strong> {date_str}</div>
                <div style="font-size:13px;margin-bottom:6px;"><strong>Lieu :</strong> {location_str}</div>
                <div style="font-size:13px;"><strong>Tarif :</strong> {amount_str}</div>
            </div>
            <p style="font-size:13.5px;line-height:1.6;color:#4a303b;">{status_note_html}</p>
            {btn_html}
        </div>
        <div style="background:#1d0712;color:#e5cad5;text-align:center;padding:14px 20px;font-size:12px;">
            COM.S.AS • Département d'Informatique, Université de Yaoundé I • COFESTI 2026
        </div>
    </div>
</body>
</html>"""

    text_body = (
        f"Bonjour {participant_name},\n\n"
        f"Votre inscription à {event_title} est enregistrée.\n"
        f"Code Billet : {ticket_code}\n"
        f"Date & Horaire : {date_str}\n"
        f"Lieu : {location_str}\n"
        f"Tarif : {amount_str}\n\n"
        f"{status_note_txt}\n"
        + (f"\nLien vers votre billet : {pass_url}\n" if pass_url else "")
        + "\nCOM.S.AS - Université de Yaoundé I"
    )

    def _dispatch():
        try:
            msg = EmailMultiAlternatives(
                subject=subject,
                body=text_body,
                from_email=from_email,
                to=[to_email],
            )
            msg.attach_alternative(html_body, "text/html")
            if pdf_bytes:
                msg.attach(pdf_filename, pdf_bytes, "application/pdf")
            msg.send(fail_silently=False)
            logger.info("[COFESTI EMAIL] Billet envoyé à %s (%s)", to_email, pdf_filename)
        except Exception as exc:
            logger.warning("[COFESTI EMAIL] Échec envoi à %s: %s", to_email, exc)

    if async_send and not getattr(settings, 'TESTING', False):
        t = threading.Thread(target=_dispatch, daemon=True)
        t.start()
        return True
    _dispatch()
    return True


def send_sponsorship_pass_email(participant, async_send=True):
    """Envoie le Pass Gala VIP COFESTI 2026 en PDF par e-mail au Parrain, Co-parrain ou Filleul."""
    email = getattr(participant, 'email', '')
    if not email:
        return False

    site_url = getattr(settings, 'SITE_URL', 'https://www.comsas-uy1.com').rstrip('/')
    verify_url = f"{site_url}{reverse('ticket_verify', kwargs={'uuid': participant.uuid})}"
    pass_url = f"{site_url}{reverse('sponsorship_success', kwargs={'uuid': participant.uuid})}"

    pdf_buf = render_gala_pass_pdf(participant, verify_url)
    pdf_bytes = pdf_buf.getvalue()

    is_mentor = hasattr(participant, 'profession')
    mentor_role = getattr(participant, 'role', 'parrain') if is_mentor else 'filleul'
    if is_mentor:
        role_label = "Co-parrain" if mentor_role == 'co_parrain' else "Parrain"
        amount_str = "Gratuit (0 FCFA)"
    else:
        role_label = "Filleul"
        amt = int(getattr(participant, 'amount', 5000) or 5000)
        amount_str = f"{amt:,} FCFA".replace(',', ' ')

    gala_date = _get_gala_event_date()
    date_str = f"{_format_french_date(gala_date, include_weekday=True)} • 18h00 - 22h00"
    full_name = f"{participant.first_name} {participant.last_name}".strip()
    safe_name = full_name.replace(' ', '_') or 'Invite'
    short_code = str(participant.uuid).upper().replace('-', '')[:10]

    return send_cofesti_ticket_email(
        to_email=email,
        subject=f"Votre Pass VIP Soirée de Parrainage & Grand Gala COFESTI 2026 ({role_label})",
        participant_name=full_name,
        event_title=f"Soirée de Parrainage & Grand Gala COFESTI 2026 ({role_label})",
        date_str=date_str,
        location_str="Restaurant Universitaire N° 2, Campus UY1",
        ticket_code=short_code,
        is_paid=bool(getattr(participant, 'is_paid', False)),
        amount_str=amount_str,
        pdf_bytes=pdf_bytes,
        pdf_filename=f"Pass_Gala_COFESTI_2026_{safe_name}.pdf",
        pass_url=pass_url,
        async_send=async_send,
    )


def render_picnic_pass_pdf(booking, verify_url):
    """
    Génère un Billet VIP officiel pour les Pique-niques & Cinéma COFESTI 2026
    (ex: Jeudi 17 décembre 2026 • Otaku Expérience au Musée National).
    Format : 210mm x 92mm.
    """
    from reportlab.lib.units import mm

    buffer = BytesIO()
    ticket_width = 210 * mm
    ticket_height = 92 * mm
    p = canvas.Canvas(buffer, pagesize=(ticket_width, ticket_height))

    C_VELVET_DARK = colors.HexColor('#1D0712')
    C_VELVET_MID = colors.HexColor('#350B20')
    C_ROSE = colors.HexColor('#E91E63')
    C_ROSE_DARK = colors.HexColor('#AD1457')
    C_ROSE_BG = colors.HexColor('#FDF4F7')
    C_ROSE_WM = colors.HexColor('#FCF2F6')
    C_GOLD = colors.HexColor('#C9A227')
    C_GOLD_LIGHT = colors.HexColor('#F3D27A')
    C_GOLD_DARK = colors.HexColor('#9C7612')
    C_TEXT_DARK = colors.HexColor('#1A0A10')
    C_TEXT_MUTED = colors.HexColor('#6B4C59')
    C_IVORY = colors.HexColor('#FFFDFD')
    C_RED = colors.HexColor('#C62828')
    C_RED_BG = colors.HexColor('#FEF2F2')

    picnic = booking.picnic
    is_paid = bool(getattr(booking, 'is_paid', False))
    theme_title = (picnic.theme or "Pique-nique COFESTI").upper()
    date_long = _format_french_date(picnic.picnic_date, include_weekday=True)
    date_short = picnic.picnic_date.strftime('%d.%m.%Y') if picnic.picnic_date else "17.12.2026"
    location = (picnic.location or "Musée National, Yaoundé").strip()
    amt = int(picnic.price or 0)
    amount_str = "GRATUIT (0 FCFA)" if amt <= 0 else f"{amt:,} FCFA".replace(',', ' ')
    full_name = (booking.full_name or "PARTICIPANT").strip().upper()
    code = (booking.ticket_code or f"PIQ-{booking.id}").upper()
    level_str = (booking.level or "Étudiant UY1").strip()

    stub_width = 45 * mm

    # 1. Fond ivoire + filigrane
    p.setFillColor(C_IVORY)
    p.rect(0, 0, ticket_width, ticket_height, fill=1, stroke=0)

    p.saveState()
    p.translate(stub_width + (ticket_width - stub_width) / 2, ticket_height / 2)
    p.rotate(12)
    p.setFont("Helvetica-Bold", 32)
    p.setFillColor(C_ROSE_WM)
    p.drawCentredString(0, -4 * mm, "COFESTI 2026")
    p.restoreState()

    # 2. Souche gauche Velours Bordeaux + bande Rose
    p.setFillColor(C_VELVET_DARK)
    p.rect(0, 0, stub_width, ticket_height, fill=1, stroke=0)
    p.setFillColor(C_VELVET_MID)
    p.rect(3.5 * mm, ticket_height - 34 * mm, stub_width - 4.5 * mm, 34 * mm, fill=1, stroke=0)
    p.setFillColor(C_ROSE)
    p.rect(0, 0, 3.5 * mm, ticket_height, fill=1, stroke=0)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.9)
    p.line(stub_width - 1.2 * mm, 3 * mm, stub_width - 1.2 * mm, ticket_height - 3 * mm)

    stub_cx = (stub_width + 3.5 * mm) / 2 - 0.5 * mm

    p.setFont("Helvetica-Bold", 8.5)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, ticket_height - 13 * mm, "COFESTI 2026")
    p.setFont("Helvetica-Bold", 10)
    p.setFillColor(colors.white)
    p.drawCentredString(stub_cx, ticket_height - 19 * mm, "PIQUE-NIQUE")

    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.6)
    p.line(stub_cx - 12 * mm, ticket_height - 23 * mm, stub_cx + 12 * mm, ticket_height - 23 * mm)

    rp_w = 32 * mm
    p.setFillColor(C_ROSE)
    p.roundRect(stub_cx - rp_w / 2, ticket_height - 32 * mm, rp_w, 6 * mm, 2.5 * mm, fill=1, stroke=0)
    p.setFont("Helvetica-Bold", 7.4)
    p.setFillColor(colors.white)
    p.drawCentredString(stub_cx, ticket_height - 30 * mm, "PASS SORTIE")

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, 49 * mm, "DATE & HEURE")
    p.setFont("Helvetica-Bold", 9.2)
    p.setFillColor(colors.white)
    p.drawCentredString(stub_cx, 44 * mm, date_short)
    p.setFont("Helvetica-Bold", 9)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, 38.5 * mm, "14H00 - 22H00")
    p.setFont("Helvetica", 6.2)
    p.setFillColor(colors.HexColor('#E5CAD5'))
    if 'musée national' in location.lower() or 'musee national' in location.lower():
        p.drawCentredString(stub_cx, 33.5 * mm, "MUSÉE NATIONAL")
        p.drawCentredString(stub_cx, 30 * mm, "YAOUNDÉ, CAMEROUN")
    else:
        p.drawCentredString(stub_cx, 33.5 * mm, location[:20].upper())
        p.drawCentredString(stub_cx, 30 * mm, "YAOUNDÉ, CAMEROUN")

    # Code-barres décoratif
    bar_widths = [1.0, 0.5, 1.7, 0.7, 1.2, 0.5, 1.6, 0.6, 1.9, 0.5, 0.9, 1.4, 0.5, 1.2, 0.8, 1.6]
    total_bw = sum(bar_widths) + (len(bar_widths) - 1) * 0.9 * mm
    cur_bx = stub_cx - total_bw / 2
    for idx, bw in enumerate(bar_widths):
        p.setFillColor(C_GOLD_LIGHT if idx % 5 == 0 else colors.white)
        p.rect(cur_bx, 12 * mm, bw, 11 * mm, fill=1, stroke=0)
        cur_bx += bw + 0.9 * mm

    p.setFont("Helvetica-Bold", 6.5)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, 7 * mm, f"CODE : {code}")

    # Perforation + encoches
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.8)
    p.setDash(2.5, 2.5)
    p.line(stub_width, 4 * mm, stub_width, ticket_height - 4 * mm)
    p.setDash()
    p.setFillColor(colors.white)
    p.circle(stub_width, ticket_height, 2.5 * mm, fill=1, stroke=0)
    p.circle(stub_width, 0, 2.5 * mm, fill=1, stroke=0)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.7)
    p.circle(stub_width, ticket_height, 2.5 * mm, fill=0, stroke=1)
    p.circle(stub_width, 0, 2.5 * mm, fill=0, stroke=1)

    # Double cadre partie principale
    p.setStrokeColor(C_ROSE)
    p.setLineWidth(1.1)
    p.rect(stub_width + 3 * mm, 2 * mm, ticket_width - stub_width - 5 * mm, ticket_height - 4 * mm, fill=0, stroke=1)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.6)
    p.rect(stub_width + 4.3 * mm, 3.3 * mm, ticket_width - stub_width - 7.6 * mm, ticket_height - 6.6 * mm, fill=0, stroke=1)

    # 3. En-tête
    main_x = stub_width + 7.5 * mm
    right_edge = ticket_width - 7 * mm
    header_top = ticket_height - 6.5 * mm

    uy1_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'uy1.png')
    comsas_path = os.path.join(settings.BASE_DIR, 'static', 'images', 'comsas.png')
    logo_s = 11.5 * mm
    if os.path.exists(uy1_path):
        try:
            p.drawImage(ImageReader(uy1_path), main_x, header_top - logo_s, width=logo_s, height=logo_s, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass
    if os.path.exists(comsas_path):
        try:
            p.drawImage(ImageReader(comsas_path), main_x + logo_s + 2.5 * mm, header_top - logo_s, width=logo_s, height=logo_s, mask='auto', preserveAspectRatio=True)
        except Exception:
            pass

    inst_x = main_x + logo_s * 2 + 5.5 * mm
    p.setFont("Helvetica-Bold", 7.6)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(inst_x, header_top - 4 * mm, "UNIVERSITÉ DE YAOUNDÉ I • FACULTÉ DES SCIENCES")
    p.setFont("Helvetica", 6.8)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(inst_x, header_top - 8.2 * mm, "Département d'Informatique • Computer Science Association (COM.S.AS)")

    pill_w = 39 * mm
    pill_h = 6 * mm
    pill_x = right_edge - pill_w
    pill_y = header_top - 8.2 * mm
    if not is_paid:
        p.setFillColor(C_RED)
        p.roundRect(pill_x, pill_y, pill_w, pill_h, 2.5 * mm, fill=1, stroke=0)
        p.setFont("Helvetica-Bold", 6.8)
        p.setFillColor(colors.white)
        p.drawCentredString(pill_x + pill_w / 2, pill_y + 1.9 * mm, "BILLET NON PAYÉ")
    else:
        p.setFillColor(C_ROSE)
        p.setStrokeColor(C_GOLD_LIGHT)
        p.setLineWidth(0.7)
        p.roundRect(pill_x, pill_y, pill_w, pill_h, 2.5 * mm, fill=1, stroke=1)
        p.setFont("Helvetica-Bold", 6.8)
        p.setFillColor(colors.white)
        p.drawCentredString(pill_x + pill_w / 2, pill_y + 1.9 * mm, "PASS CONFIRMÉ")

    sep_y = header_top - logo_s - 2 * mm
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.7)
    p.line(main_x, sep_y, right_edge, sep_y)

    # 4. Titre sortie
    p.setFont("Helvetica-Bold", 6.8)
    p.setFillColor(C_GOLD_DARK)
    p.drawString(main_x, sep_y - 4.2 * mm, "BILLET OFFICIEL • PIQUE-NIQUE & CINÉMA PLEIN AIR COFESTI 2026")

    title_str = f"PIQUE-NIQUE : {theme_title}"
    t_fs = 13.0
    max_tw = right_edge - main_x - 36 * mm
    while stringWidth(title_str, "Helvetica-Bold", t_fs) > max_tw and t_fs > 9.0:
        t_fs -= 0.5
    p.setFont("Helvetica-Bold", t_fs)
    p.setFillColor(C_ROSE_DARK)
    p.drawString(main_x, sep_y - 10 * mm, title_str)

    # 5. Infos participant & sortie + QR code
    body_top = sep_y - 14.5 * mm
    val_x = main_x + 22 * mm

    p.setFont("Helvetica-Bold", 6.5)
    p.setFillColor(C_GOLD_DARK)
    p.drawString(main_x, body_top - 2 * mm, f"PARTICIPANT • PASS {code} ({amount_str})")

    n_fs = 11.5
    while stringWidth(full_name, "Helvetica-Bold", n_fs) > (right_edge - main_x - 38 * mm) and n_fs > 8.5:
        n_fs -= 0.5
    p.setFont("Helvetica-Bold", n_fs)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(main_x, body_top - 7.5 * mm, full_name)

    p.setFont("Helvetica", 7.4)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, body_top - 11.5 * mm, f"Niveau : {level_str} • Tél : {booking.phone or '-'}")

    p.setStrokeColor(colors.HexColor('#F1DCE4'))
    p.setLineWidth(0.5)
    p.line(main_x, body_top - 14 * mm, right_edge - 36 * mm, body_top - 14 * mm)

    row_y = body_top - 18.8 * mm
    row_step = 5.2 * mm

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, row_y, "DATE :")
    p.setFont("Helvetica-Bold", 8.6)
    p.setFillColor(C_ROSE_DARK)
    p.drawString(val_x, row_y, date_long)

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, row_y - row_step, "HORAIRE :")
    p.setFont("Helvetica-Bold", 8.4)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(val_x, row_y - row_step, "14h00 - 19h00 (Pique-nique) • 19h00 (Cinéma plein air)")

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, row_y - row_step * 2, "LIEU :")
    p.setFont("Helvetica-Bold", 8.2)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(val_x, row_y - row_step * 2, location[:52])

    p.setFont("Helvetica-Bold", 7)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, row_y - row_step * 3, "INCLUS :")
    p.setFont("Helvetica", 7.3)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(val_x, row_y - row_step * 3, "Accès site, animations thématiques, collation & projection")

    # QR Code à droite
    qr_s = 27 * mm
    qx = right_edge - qr_s - 1.5 * mm
    qy = body_top - qr_s - 1 * mm
    qr = qrcode.QRCode(box_size=6, border=0)
    qr.add_data(verify_url)
    qr.make(fit=True)
    qr_buf = BytesIO()
    qr.make_image(fill_color="#1D0712", back_color="white").save(qr_buf, 'PNG')
    qr_buf.seek(0)

    p.setFillColor(colors.white)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.9)
    p.roundRect(qx - 1.8 * mm, qy - 1.8 * mm, qr_s + 3.6 * mm, qr_s + 3.6 * mm, 2 * mm, fill=1, stroke=1)
    p.drawImage(ImageReader(qr_buf), qx, qy, width=qr_s, height=qr_s)
    p.setFont("Helvetica-Bold", 5.8)
    p.setFillColor(C_ROSE_DARK)
    p.drawCentredString(qx + qr_s / 2, qy - 5 * mm, "SCANNER À L'ENTRÉE")

    # 6. Pied de billet
    footer_h = 7.2 * mm
    footer_y = 5.5 * mm
    footer_w = right_edge - main_x
    if not is_paid:
        p.setFillColor(C_RED_BG)
        p.setStrokeColor(C_RED)
        p.setLineWidth(0.7)
        p.roundRect(main_x, footer_y, footer_w, footer_h, 2 * mm, fill=1, stroke=1)
        msg = f"NON PAYÉ : Veuillez contacter le comité d'organisation pour régler votre billet ({amount_str}) avant le {date_long}."
        fs = 6.6
        while stringWidth(msg, "Helvetica-Bold", fs) > (footer_w - 8 * mm) and fs > 5.0:
            fs -= 0.2
        p.setFont("Helvetica-Bold", fs)
        p.setFillColor(C_RED)
        p.drawCentredString(main_x + footer_w / 2, footer_y + 2.4 * mm, msg)
    else:
        p.setFillColor(C_ROSE_BG)
        p.setStrokeColor(C_GOLD)
        p.setLineWidth(0.6)
        p.roundRect(main_x, footer_y, footer_w, footer_h, 2 * mm, fill=1, stroke=1)
        msg = "Pass nominatif officiel COM.S.AS • Présentez ce billet (PDF ou imprimé) au point d'accueil du pique-nique."
        fs = 6.8
        while stringWidth(msg, "Helvetica-Bold", fs) > (footer_w - 8 * mm) and fs > 5.0:
            fs -= 0.2
        p.setFont("Helvetica-Bold", fs)
        p.setFillColor(C_TEXT_MUTED)
        p.drawCentredString(main_x + footer_w / 2, footer_y + 2.4 * mm, msg)

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer


def send_picnic_pass_email(booking, async_send=True):
    """Envoie le billet PDF Pique-nique COFESTI 2026 par e-mail au participant."""
    email = getattr(booking, 'email', '')
    if not email:
        return False

    site_url = getattr(settings, 'SITE_URL', 'https://www.comsas-uy1.com').rstrip('/')
    pass_url = f"{site_url}{reverse('cofesti_picnic_pass', kwargs={'ticket_code': booking.ticket_code})}"
    verify_url = f"{site_url}{reverse('cofesti_picnic_pass', kwargs={'ticket_code': booking.ticket_code})}"

    pdf_buf = render_picnic_pass_pdf(booking, verify_url)
    pdf_bytes = pdf_buf.getvalue()

    picnic = booking.picnic
    date_str = f"{_format_french_date(picnic.picnic_date, include_weekday=True)} • 14h00 - 22h00"
    amt = int(picnic.price or 0)
    amount_str = "Gratuit (0 FCFA)" if amt <= 0 else f"{amt:,} FCFA".replace(',', ' ')

    return send_cofesti_ticket_email(
        to_email=email,
        subject=f"Votre Billet Pique-nique COFESTI 2026 : {picnic.theme} ({booking.ticket_code})",
        participant_name=booking.full_name,
        event_title=f"Pique-nique COFESTI 2026 : {picnic.theme}",
        date_str=date_str,
        location_str=picnic.location,
        ticket_code=booking.ticket_code,
        is_paid=bool(booking.is_paid),
        amount_str=amount_str,
        pdf_bytes=pdf_bytes,
        pdf_filename=f"Billet_PiqueNique_{booking.ticket_code}.pdf",
        pass_url=pass_url,
        async_send=async_send,
    )


def render_team_pass_pdf(team, verify_url):
    """Génère le Pass officiel Équipe Sports & Gaming COFESTI 2026 au format PDF (210mm x 92mm)."""
    from reportlab.lib.units import mm

    buffer = BytesIO()
    ticket_width = 210 * mm
    ticket_height = 92 * mm
    p = canvas.Canvas(buffer, pagesize=(ticket_width, ticket_height))

    C_VELVET_DARK = colors.HexColor('#1D0712')
    C_ROSE = colors.HexColor('#E91E63')
    C_ROSE_DARK = colors.HexColor('#AD1457')
    C_ROSE_BG = colors.HexColor('#FDF4F7')
    C_GOLD = colors.HexColor('#C9A227')
    C_GOLD_LIGHT = colors.HexColor('#F3D27A')
    C_TEXT_DARK = colors.HexColor('#1A0A10')
    C_TEXT_MUTED = colors.HexColor('#6B4C59')
    C_RED = colors.HexColor('#C62828')
    C_RED_BG = colors.HexColor('#FEF2F2')

    tournament = team.tournament
    is_paid = bool(team.is_confirmed)
    amt = int(tournament.registration_fee or 0)
    amount_str = "GRATUIT (0 FCFA)" if amt <= 0 else f"{amt:,} FCFA".replace(',', ' ')
    code = (team.transaction_id or f"SPORT-{team.id}").upper()
    stub_width = 45 * mm

    p.setFillColor(colors.HexColor('#FFFDFD'))
    p.rect(0, 0, ticket_width, ticket_height, fill=1, stroke=0)

    p.setFillColor(C_VELVET_DARK)
    p.rect(0, 0, stub_width, ticket_height, fill=1, stroke=0)
    p.setFillColor(C_ROSE)
    p.rect(0, 0, 3.5 * mm, ticket_height, fill=1, stroke=0)

    stub_cx = (stub_width + 3.5 * mm) / 2
    p.setFont("Helvetica-Bold", 8.5)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, ticket_height - 15 * mm, "COFESTI 2026")
    p.setFont("Helvetica-Bold", 10)
    p.setFillColor(colors.white)
    p.drawCentredString(stub_cx, ticket_height - 21 * mm, "SPORTS & GAMING")
    p.setFont("Helvetica-Bold", 7.2)
    p.setFillColor(C_GOLD_LIGHT)
    p.drawCentredString(stub_cx, 40 * mm, f"RÉF : {code[:14]}")

    p.setStrokeColor(C_ROSE)
    p.setLineWidth(1.1)
    p.rect(stub_width + 3 * mm, 2 * mm, ticket_width - stub_width - 5 * mm, ticket_height - 4 * mm, fill=0, stroke=1)
    p.setStrokeColor(C_GOLD)
    p.setLineWidth(0.6)
    p.rect(stub_width + 4.3 * mm, 3.3 * mm, ticket_width - stub_width - 7.6 * mm, ticket_height - 6.6 * mm, fill=0, stroke=1)

    main_x = stub_width + 7.5 * mm
    right_edge = ticket_width - 7 * mm

    p.setFont("Helvetica-Bold", 8)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(main_x, ticket_height - 11 * mm, "UNIVERSITÉ DE YAOUNDÉ I • COM.S.AS • COFESTI 2026")

    pill_w = 39 * mm
    pill_x = right_edge - pill_w
    pill_y = ticket_height - 14.5 * mm
    p.setFillColor(C_ROSE if is_paid else C_RED)
    p.roundRect(pill_x, pill_y, pill_w, 6 * mm, 2.5 * mm, fill=1, stroke=0)
    p.setFont("Helvetica-Bold", 6.8)
    p.setFillColor(colors.white)
    p.drawCentredString(pill_x + pill_w / 2, pill_y + 1.9 * mm, "INSCRIPTION VALIDÉE" if is_paid else "BILLET NON PAYÉ")

    p.setFont("Helvetica-Bold", 13)
    p.setFillColor(C_ROSE_DARK)
    p.drawString(main_x, ticket_height - 24 * mm, f"PASS ÉQUIPE : {team.name.upper()[:36]}")

    p.setFont("Helvetica-Bold", 8.5)
    p.setFillColor(C_TEXT_DARK)
    p.drawString(main_x, ticket_height - 34 * mm, f"Tournoi : {tournament.title[:50]}")
    p.setFont("Helvetica", 8)
    p.setFillColor(C_TEXT_MUTED)
    p.drawString(main_x, ticket_height - 41 * mm, f"Capitaine : {team.captain_name} • Tél : {team.captain_phone}")
    p.drawString(main_x, ticket_height - 47 * mm, f"Niveau / Classe : {team.level_or_class} • Frais : {amount_str}")
    p.drawString(main_x, ticket_height - 53 * mm, f"Lieu : {tournament.location[:52]}")

    qr_s = 26 * mm
    qx = right_edge - qr_s - 1.5 * mm
    qy = 22 * mm
    qr = qrcode.QRCode(box_size=6, border=0)
    qr.add_data(verify_url)
    qr.make(fit=True)
    qr_buf = BytesIO()
    qr.make_image(fill_color="#1D0712", back_color="white").save(qr_buf, 'PNG')
    qr_buf.seek(0)
    p.setStrokeColor(C_GOLD)
    p.roundRect(qx - 1.5 * mm, qy - 1.5 * mm, qr_s + 3 * mm, qr_s + 3 * mm, 2 * mm, fill=0, stroke=1)
    p.drawImage(ImageReader(qr_buf), qx, qy, width=qr_s, height=qr_s)

    footer_w = right_edge - main_x
    p.setFillColor(C_ROSE_BG if is_paid else C_RED_BG)
    p.setStrokeColor(C_GOLD if is_paid else C_RED)
    p.roundRect(main_x, 5.5 * mm, footer_w, 7.2 * mm, 2 * mm, fill=1, stroke=1)
    msg = (
        "Pass officiel équipe COFESTI 2026 • Présentez ce document avant le début de la rencontre."
        if is_paid else
        f"NON PAYÉ : Veuillez contacter le comité d'organisation pour régler vos frais ({amount_str}) avant la compétition."
    )
    p.setFont("Helvetica-Bold", 6.5)
    p.setFillColor(C_TEXT_MUTED if is_paid else C_RED)
    p.drawCentredString(main_x + footer_w / 2, 7.9 * mm, msg)

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer


def send_team_pass_email(team, async_send=True):
    """Envoie le Pass Équipe PDF par e-mail au capitaine."""
    email = getattr(team, 'captain_email', '')
    if not email:
        return False
    site_url = getattr(settings, 'SITE_URL', 'https://www.comsas-uy1.com').rstrip('/')
    pdf_url = f"{site_url}{reverse('cofesti_team_pass_pdf', kwargs={'team_id': team.id})}"
    pdf_bytes = render_team_pass_pdf(team, pdf_url).getvalue()
    amt = int(team.tournament.registration_fee or 0)
    amount_str = "Gratuit (0 FCFA)" if amt <= 0 else f"{amt:,} FCFA".replace(',', ' ')
    return send_cofesti_ticket_email(
        to_email=email,
        subject=f"Votre Pass Équipe COFESTI 2026 : {team.name} ({team.tournament.title})",
        participant_name=team.captain_name,
        event_title=f"COFESTI Sports & Gaming : {team.tournament.title}",
        date_str="COFESTI 2026 (Voir calendrier officiel)",
        location_str=team.tournament.location,
        ticket_code=team.transaction_id or f"SPORT-{team.id}",
        is_paid=bool(team.is_confirmed),
        amount_str=amount_str,
        pdf_bytes=pdf_bytes,
        pdf_filename=f"Pass_Equipe_{team.id}_{team.name.replace(' ', '_')}.pdf",
        pass_url=pdf_url,
        async_send=async_send,
    )

"""
Routes pour la gestion avancée des étudiants par l'administration.
Permet le filtrage par filière, niveau, statut de dépôt, et export des données.
"""
from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import jwt_required
from ..utils.security import admin_only
from ..models import db, User, Student, Rapport, Soutenance, StudentDefenseFile, DocumentSubmission, DocumentVerification, RequiredDocument, DefenseCampaign
from .defense_routes import get_defense_file_status, _student_matches_campaign
from sqlalchemy import or_
from datetime import datetime

admin_students_bp = Blueprint('admin_students_bp', __name__, url_prefix='/api/admin/students')

# Même vocabulaire que le badge de la liste : Déposé / Incomplet / Non déposé.
_DEPOSITED_STATUSES = {'submitted', 'validated', 'complete'}


def _deposit_snapshot(user_id):
    """Statut de dépôt unique, partagé par la liste, le filtre et les compteurs.

    Un rapport seul ne compte pas comme un dépôt. Seul le dossier de soutenance
    décide : complete/validated = déposé, incomplete = incomplet,
    absent, pending ou rejected = pas déposé.

    Tout est recalculé à la volée (statut du dossier, campagne de référence,
    documents manquants) pour rester correct quel que soit l'étudiant.
    """
    has_rapport = Rapport.query.filter_by(auteur_id=user_id).first() is not None

    # Campagne de référence : la plus récente campagne active ciblant l'étudiant
    student_info = Student.query.filter_by(user_id=user_id).first()
    campaigns = DefenseCampaign.query.filter_by(is_active=True).order_by(
        DefenseCampaign.start_date.desc(), DefenseCampaign.id.desc()
    ).all()
    campaign = None
    for c in campaigns:
        if student_info is not None and _student_matches_campaign(student_info, c):
            campaign = c
            break
    if campaign is None:
        campaign = campaigns[0] if campaigns else None

    # Dossier de l'étudiant pour cette campagne (pas un .first() arbitraire)
    defense_file = None
    if campaign is not None:
        defense_file = StudentDefenseFile.query.filter_by(
            campaign_id=campaign.id, student_id=user_id
        ).first()
    if defense_file is None and campaign is None:
        defense_file = StudentDefenseFile.query.filter_by(student_id=user_id).order_by(
            StudentDefenseFile.id.desc()
        ).first()

    # Documents manquants pour la campagne de référence, quel que soit le statut.
    # None = pas de campagne de référence (rien à comparer).
    missing_files = None
    if campaign is not None:
        required = RequiredDocument.query.filter_by(campaign_id=campaign.id).all()
        covered_ids = set()
        if defense_file is not None:
            covered_ids = {
                ds.required_document_id
                for ds in DocumentSubmission.query.filter_by(defense_file_id=defense_file.id).all()
            }
            # Documents vérifiés physiquement (papier) sans soumission numérique
            covered_ids |= {
                v.required_document_id
                for v in DocumentVerification.query.filter_by(
                    defense_file_id=defense_file.id, submission_id=None
                ).all()
            }
        missing_files = [req.name for req in required if req.id not in covered_ids]

    # Statut recalculé en direct depuis les soumissions réelles
    if defense_file is None:
        status = 'not_submitted'
    else:
        computed = get_defense_file_status(defense_file)
        if computed in ('complete', 'validated', 'incomplete'):
            status = computed
        else:
            status = 'not_submitted'

    return {
        'status': status,
        'has_rapport': has_rapport,
        'missing_files': missing_files,
        'defense_file': defense_file,
    }


def _matches_status_filter(status, status_filter, has_soutenance=True):
    """Vérifie si le statut d'un dossier correspond au filtre demandé."""
    if not status_filter or status_filter == 'all':
        return True
    if status_filter == 'submitted':
        return status in _DEPOSITED_STATUSES
    if status_filter == 'not_submitted':
        return status == 'not_submitted'
    if status_filter == 'incomplete':
        return status == 'incomplete'
    if status_filter == 'no_soutenance':
        return not has_soutenance
    return True


@admin_students_bp.route('/', methods=['GET'])
@jwt_required()
@admin_only
def get_students_filtered():
    """
    Récupère les étudiants avec filtrage avancé.
    Paramètres de requête :
    - filiere: Filtrer par filière
    - niveau: Filtrer par niveau
    - status: 'submitted' (a déposé), 'not_submitted' (n'a pas déposé), 'all'
    - search: Recherche par nom, email, CIN, CNE
    """
    try:
        # Récupérer les paramètres de filtrage
        filiere_filter = request.args.get('filiere')
        niveau_filter = request.args.get('niveau')
        status_filter = request.args.get('status', 'all')
        search_filter = request.args.get('search', '')

        # Requête de base : JOIN User + Student
        query = db.session.query(
            User.id,
            User.prenom,
            User.name,
            User.email,
            User.role,
            Student.cin,
            Student.cne,
            Student.filiere,
            Student.niveau,
            Student.tel,
            User.created_at
        ).join(Student, User.id == Student.user_id).filter(User.role == 'student')

        # Appliquer les filtres
        if filiere_filter and filiere_filter != 'all':
            query = query.filter(Student.filiere == filiere_filter)

        if niveau_filter and niveau_filter != 'all':
            # Normaliser le filtre pour gérer les variations d'encodage
            normalized_niveau = niveau_filter
            if niveau_filter == '1ère année':
                normalized_niveau = '1ere annee'
            elif niveau_filter == '2ème année':
                normalized_niveau = '2eme annee'
            elif niveau_filter == '3ème année':
                normalized_niveau = '3eme annee'
            query = query.filter(or_(Student.niveau == normalized_niveau, Student.niveau == niveau_filter))

        if search_filter:
            search_term = f'%{search_filter}%'
            query = query.filter(
                or_(
                    User.prenom.ilike(search_term),
                    User.name.ilike(search_term),
                    User.email.ilike(search_term),
                    Student.cin.ilike(search_term),
                    Student.cne.ilike(search_term)
                )
            )

        # Récupérer tous les étudiants d'abord pour filtrer par statut
        students = query.all()

        # Filtrer par le même statut que le badge (Déposé / Incomplet / Non déposé)
        filtered_students = []
        for student in students:
            snapshot = _deposit_snapshot(student.id)
            has_rapport = snapshot['has_rapport']
            status = snapshot['status']
            missing_files = snapshot['missing_files']
            has_soutenance = Soutenance.query.filter_by(student_id=student.id).first() is not None

            if not _matches_status_filter(status, status_filter, has_soutenance):
                continue

            # Soutenance details
            soutenance_date = None
            soutenance_heure = None
            soutenance_salle = None
            if has_soutenance:
                s = Soutenance.query.filter_by(student_id=student.id).first()
                if s:
                    soutenance_date = s.date_soutenance.isoformat() if s.date_soutenance else None
                    soutenance_heure = s.heure_debut.strftime('%H:%M') if s.heure_debut else None
                    soutenance_salle = s.salle.name if s.salle else None

            # Ajouter les informations de statut
            student_dict = {
                'id': student.id,
                'prenom': student.prenom,
                'name': student.name,
                'email': student.email,
                'role': student.role,
                'cin': student.cin,
                'cne': student.cne,
                'filiere': student.filiere,
                'niveau': student.niveau,
                'tel': student.tel,
                'created_at': student.created_at.isoformat() if student.created_at else None,
                'has_rapport': has_rapport,
                'has_soutenance': has_soutenance,
                'status': status,
                'missing_files': missing_files,
                'soutenance_date': soutenance_date,
                'soutenance_heure': soutenance_heure,
                'soutenance_salle': soutenance_salle
            }
            filtered_students.append(student_dict)

        return jsonify({
            'students': filtered_students,
            'total': len(filtered_students),
            'filters': {
                'filiere': filiere_filter,
                'niveau': niveau_filter,
                'status': status_filter,
                'search': search_filter
            }
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_students_bp.route('/stats', methods=['GET'])
@jwt_required()
@admin_only
def get_students_stats():
    """
    Récupère les statistiques des étudiants (total, par filière, par niveau, par statut).
    Accepte les mêmes filtres que l'endpoint principal: filiere, niveau, status, search, exclude_filiere
    """
    try:
        # Récupérer les paramètres de filtrage
        filiere_filter = request.args.get('filiere')
        niveau_filter = request.args.get('niveau')
        status_filter = request.args.get('status', 'all')
        search_filter = request.args.get('search', '')
        exclude_filieres = request.args.getlist('exclude_filiere')

        # Requête de base : JOIN User + Student
        query = db.session.query(
            User.id,
            User.prenom,
            User.name,
            User.email,
            User.role,
            Student.cin,
            Student.cne,
            Student.filiere,
            Student.niveau,
            Student.tel,
            User.created_at
        ).join(Student, User.id == Student.user_id).filter(User.role == 'student')

        # Appliquer les filtres
        if filiere_filter and filiere_filter != 'all':
            query = query.filter(Student.filiere == filiere_filter)

        if niveau_filter and niveau_filter != 'all':
            # Normaliser le filtre pour gérer les variations d'encodage
            normalized_niveau = niveau_filter
            if niveau_filter == '1ère année':
                normalized_niveau = '1ere annee'
            elif niveau_filter == '2ème année':
                normalized_niveau = '2eme annee'
            elif niveau_filter == '3ème année':
                normalized_niveau = '3eme annee'
            query = query.filter(or_(Student.niveau == normalized_niveau, Student.niveau == niveau_filter))

        if search_filter:
            search_term = f'%{search_filter}%'
            query = query.filter(
                or_(
                    User.prenom.ilike(search_term),
                    User.name.ilike(search_term),
                    User.email.ilike(search_term),
                    Student.cin.ilike(search_term),
                    Student.cne.ilike(search_term)
                )
            )

        # Exclure certaines filières (commenté pour afficher toutes les filières)
        # if exclude_filieres:
        # query = query.filter(~Student.filiere.in_(exclude_filieres))

        # Récupérer tous les étudiants filtrés
        students = query.all()

        # Filtrer par statut de dépôt (même logique que la liste)
        filtered_students = []
        for student in students:
            snapshot = _deposit_snapshot(student.id)
            has_rapport = snapshot['has_rapport']
            status = snapshot['status']

            # Déterminer le statut pour le filtrage
            if not _matches_status_filter(status, status_filter, has_soutenance=True):
                continue

            filtered_students.append((student, has_rapport, status))

        # Calculer les statistiques sur les étudiants filtrés (même logique que la liste)
        total_students = len(filtered_students)
        students_with_rapport = sum(1 for _, has_rapport, _ in filtered_students if has_rapport)
        students_not_submitted = sum(1 for _, _, status in filtered_students if status == 'not_submitted')

        # Par filière (sur les filtrés)
        by_filiere_dict = {}
        for student, _, _ in filtered_students:
            f = student.filiere or 'N/A'
            by_filiere_dict[f] = by_filiere_dict.get(f, 0) + 1
        by_filiere = [{'filiere': f, 'count': c} for f, c in by_filiere_dict.items()]

        # Par niveau (sur les filtrés) - valeurs brutes stockées en BDD
        # (le frontend affiche les libellés accentués via replace)
        by_niveau_dict = {}
        for student, _, _ in filtered_students:
            n = student.niveau or 'N/A'
            by_niveau_dict[n] = by_niveau_dict.get(n, 0) + 1
        by_niveau = [{'niveau': n, 'count': c} for n, c in by_niveau_dict.items()]

        return jsonify({
            'total_students': total_students,
            'students_with_rapport': students_with_rapport,
            'students_not_submitted': students_not_submitted,
            'by_filiere': by_filiere,
            'by_niveau': by_niveau
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


def _get_filtered_students():
    """Étudiants filtrés — MÊME source que la liste affichée à l'écran.

    Utilise _deposit_snapshot (statut canonique) et _matches_status_filter.
    Retourne une liste de dicts : id, names, contact, filiere, niveau,
    status, missing_files, has_rapport, has_soutenance, soutenance.
    """
    filiere_filter = request.args.get('filiere', 'all')
    niveau_filter = request.args.get('niveau', 'all')
    status_filter = request.args.get('status', 'all')
    search_filter = request.args.get('search', '')
    exclude_filieres = request.args.getlist('exclude_filiere')

    query = db.session.query(
        User.id,
        User.prenom,
        User.name,
        User.email,
        Student.cin,
        Student.cne,
        Student.filiere,
        Student.niveau,
        Student.tel
    ).join(Student, User.id == Student.user_id).filter(User.role == 'student')

    if filiere_filter and filiere_filter != 'all':
        query = query.filter(Student.filiere == filiere_filter)

    if niveau_filter and niveau_filter != 'all':
        normalized_niveau = niveau_filter
        if niveau_filter == '1ère année':
            normalized_niveau = '1ere annee'
        elif niveau_filter == '2ème année':
            normalized_niveau = '2eme annee'
        elif niveau_filter == '3ème année':
            normalized_niveau = '3eme annee'
        query = query.filter(or_(Student.niveau == normalized_niveau, Student.niveau == niveau_filter))

    if search_filter:
        search_term = f'%{search_filter}%'
        query = query.filter(
            or_(
                User.prenom.ilike(search_term),
                User.name.ilike(search_term),
                User.email.ilike(search_term),
                Student.cin.ilike(search_term),
                Student.cne.ilike(search_term)
            )
        )

    if exclude_filieres:
        query = query.filter(~Student.filiere.in_(exclude_filieres))

    result = []
    for st in query.all():
        snapshot = _deposit_snapshot(st.id)
        soutenance = Soutenance.query.filter_by(student_id=st.id).first()
        has_soutenance = soutenance is not None

        if not _matches_status_filter(snapshot['status'], status_filter, has_soutenance):
            continue

        result.append({
            'id': st.id,
            'prenom': st.prenom,
            'name': st.name,
            'email': st.email,
            'cin': st.cin,
            'cne': st.cne,
            'filiere': st.filiere,
            'niveau': st.niveau,
            'status': snapshot['status'],
            'missing_files': snapshot['missing_files'],
            'has_rapport': snapshot['has_rapport'],
            'has_soutenance': has_soutenance,
            'soutenance': f"{soutenance.date_soutenance} {soutenance.heure_debut}" if soutenance else 'Non planifiée',
        })
    return result


@admin_students_bp.route('/export/pdf', methods=['GET'])
@jwt_required()
@admin_only
def export_students_pdf():
    """Exporte la liste des étudiants en PDF avec 3 sections : dossier complet, incomplet, non déposé."""
    try:
        from io import BytesIO
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib import colors
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from ..models import StudentDefenseFile, DocumentSubmission, RequiredDocument, Soutenance

        # Paramètres de filtrage (pour l'en-tête)
        filiere_filter = request.args.get('filiere', 'all')
        niveau_filter = request.args.get('niveau', 'all')
        status_filter = request.args.get('status', 'all')
        search_filter = request.args.get('search', '')

        # MÊME liste filtrée que celle affichée à l'écran
        students = _get_filtered_students()

        # Sections affichées selon le filtre Statut
        show_all_sections = status_filter in ('all', '')
        show_complete = show_all_sections or status_filter in ('submitted', 'complete', 'validated')
        show_incomplete = show_all_sections or status_filter == 'incomplete'
        show_not_submitted = show_all_sections or status_filter == 'not_submitted'

        # Répartir les étudiants filtrés dans les 3 catégories
        complete = []
        incomplete = []
        not_submitted = []
        for st in students:
            status = st['status']
            if status in _DEPOSITED_STATUSES:
                complete.append(st)
            elif status == 'incomplete':
                incomplete.append(st)
            else:
                not_submitted.append(st)

        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4),
                                leftMargin=15*mm, rightMargin=15*mm,
                                topMargin=15*mm, bottomMargin=15*mm)
        styles = getSampleStyleSheet()
        story = []
        
        # Largeur de page disponible
        page_width = 792 - 30  # A4 landscape (792) - marges (15mm each side ≈ 30pt)
        
        # Palette de couleurs
        COLOR_HEADER_BG = colors.HexColor('#1F3A5F')
        COLOR_HEADER_TEXT = colors.white
        COLOR_TEXT_BLACK = colors.HexColor('#000000')
        COLOR_TEXT_GREY = colors.HexColor('#666666')
        COLOR_BORDER = colors.HexColor('#999999')
        COLOR_ROW_ALTERNATE = colors.HexColor('#F5F5F5')
        COLOR_COMPLETE_BG = colors.HexColor('#E8F5E9')
        COLOR_COMPLETE_TEXT = colors.HexColor('#2E7D32')
        COLOR_INCOMPLETE_BG = colors.HexColor('#FFF3E0')
        COLOR_INCOMPLETE_TEXT = colors.HexColor('#B26A00')
        COLOR_NOT_SUBMITTED_BG = colors.HexColor('#FFEBEE')
        COLOR_NOT_SUBMITTED_TEXT = colors.HexColor('#C62828')
        
        # Styles
        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Title'],
            fontName='Helvetica-Bold',
            fontSize=16,
            alignment=1,  # Center
            spaceAfter=6
        )
        
        subtitle_style = ParagraphStyle(
            'SubtitleStyle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            textColor=COLOR_TEXT_GREY,
            alignment=1,
            spaceAfter=8
        )
        
        section_title_style = ParagraphStyle(
            'SectionTitle',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=13,
            spaceBefore=15,
            spaceAfter=8
        )
        
        table_header_style = ParagraphStyle(
            'TableHeader',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=9,
            textColor=COLOR_HEADER_TEXT,
            alignment=0,  # Left
            leading=12
        )
        
        table_cell_style = ParagraphStyle(
            'TableCell',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10.5,
            textColor=COLOR_TEXT_BLACK,
            alignment=0,  # Left
            leading=12,
            wordWrap='CJK'
        )
        
        status_style = ParagraphStyle(
            'StatusStyle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=11
        )
        
        def translate_status(status):
            """Traduit un statut technique de dossier en libellé français."""
            status_map = {
                'validated': 'Complet',
                'complete': 'Complet',
                'incomplete': 'Incomplet',
                'not_submitted': 'Non déposé',
                'submitted': 'Déposé',
                'rejected': 'Refusé'
            }
            return status_map.get(status, status)
        
        def get_status_badge(status):
            """Retourne un Paragraphe avec badge coloré pour le statut."""
            label = translate_status(status)
            if status in ['validated', 'complete']:
                bg = COLOR_COMPLETE_BG
                text_color = COLOR_COMPLETE_TEXT
            elif status == 'incomplete':
                bg = COLOR_INCOMPLETE_BG
                text_color = COLOR_INCOMPLETE_TEXT
            else:
                bg = COLOR_NOT_SUBMITTED_BG
                text_color = COLOR_NOT_SUBMITTED_TEXT
            
            return Paragraph(
                f'<font color="{text_color}">{label}</font>',
                ParagraphStyle(
                    'StatusBadge',
                    parent=status_style,
                    textColor=text_color,
                    backColor=bg,
                    leftIndent=3,
                    rightIndent=3,
                    topIndent=2,
                    bottomIndent=2
                )
            )
        
        def format_soutenance_date(date_str):
            """Formate la date de soutenance en JJ/MM/AAAA HH:mm."""
            if not date_str or date_str == 'Non planifiée':
                return '-'
            try:
                # Tenter de parser la date
                if ' ' in date_str:
                    parts = date_str.split()
                    if len(parts) >= 2:
                        date_part = parts[0]
                        time_part = parts[1]
                        # Format YYYY-MM-DD vers DD/MM/YYYY
                        if '-' in date_part:
                            y, m, d = date_part.split('-')
                            date_part = f"{d}/{m}/{y}"
                        return f"{date_part} {time_part}"
                return date_str
            except:
                return date_str
        
        # Styles sans retour à la ligne forcé pour les champs courts (CIN, CNE, Niveau)
        cell_nowrap_style = ParagraphStyle(
            'CellNoWrap',
            parent=table_cell_style,
            splitLongWords=0
        )

        NIVEAU_DISPLAY = {
            '1ere annee': '1ère année', '2eme annee': '2ème année', '3eme annee': '3ème année'
        }

        def create_student_table(data, has_missing_col=False):
            """Crée un tableau avec le design demandé (largeurs fixes, pas de mot coupé)."""
            if not data:
                return None

            # Largeurs en fraction de la largeur de page
            # Sans colonne manquants : Prénom 9, Nom 10, Email 22, CIN 9, CNE 9, Filière 8, Niveau 10, Statut 11, Soutenance 12
            if has_missing_col:
                col_widths_pct = [0.08, 0.09, 0.18, 0.08, 0.08, 0.07, 0.09, 0.10, 0.11, 0.12]
            else:
                col_widths_pct = [0.09, 0.10, 0.22, 0.09, 0.09, 0.08, 0.10, 0.11, 0.12]
            col_widths = [page_width * pct for pct in col_widths_pct]

            headers = ['Prénom', 'Nom', 'Email', 'CIN', 'CNE', 'Filière', 'Niveau', 'Statut', 'Soutenance']
            if has_missing_col:
                headers.append('Documents manquants')

            rows = [[Paragraph(h, table_header_style) for h in headers]]

            for st in data:
                niveau_val = NIVEAU_DISPLAY.get(st.get('niveau') or '', st.get('niveau') or 'N/A')
                row = [
                    Paragraph(str(st.get('prenom') or ''), table_cell_style),
                    Paragraph(str(st.get('name') or ''), table_cell_style),
                    Paragraph(str(st.get('email') or ''), table_cell_style),
                    Paragraph(str(st.get('cin') or ''), cell_nowrap_style),
                    Paragraph(str(st.get('cne') or ''), cell_nowrap_style),
                    Paragraph(str(st.get('filiere') or 'N/A'), cell_nowrap_style),
                    Paragraph(niveau_val, cell_nowrap_style),
                    get_status_badge(st.get('status', 'unknown')),
                    Paragraph(format_soutenance_date(st.get('soutenance')), table_cell_style)
                ]
                if has_missing_col:
                    missing_text = ', '.join(st.get('missing_files') or [])
                    row.append(Paragraph(missing_text or '-', table_cell_style))
                rows.append(row)

            table = Table(rows, colWidths=col_widths, repeatRows=1)
            
            # Style du tableau
            table_style = TableStyle([
                # En-tête
                ('BACKGROUND', (0, 0), (-1, 0), COLOR_HEADER_BG),
                ('TEXTCOLOR', (0, 0), (-1, 0), COLOR_HEADER_TEXT),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('ALIGN', (0, 0), (-1, 0), 'LEFT'),
                ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                ('LEFTPADDING', (0, 0), (-1, 0), 6),
                ('RIGHTPADDING', (0, 0), (-1, 0), 6),
                ('TOPPADDING', (0, 0), (-1, 0), 6),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                
                # Bordures fines grises sur toutes les cellules
                ('GRID', (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                
                # Cellules de données
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10.5),
                ('TEXTCOLOR', (0, 1), (-1, -1), COLOR_TEXT_BLACK),
                ('ALIGN', (0, 1), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 1), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 1), (-1, -1), 6),
                ('RIGHTPADDING', (0, 1), (-1, -1), 6),
                ('TOPPADDING', (0, 1), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
                
                # Alternance de couleurs (une ligne blanche, une ligne gris très clair)
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, COLOR_ROW_ALTERNATE]),
                
                # Empêcher le saut de page dans une ligne
                ('DONTBREAKROWS', (0, 1), (-1, -1), True),
            ])
            
            table.setStyle(table_style)
            return table
        
        # Titre
        story.append(Paragraph("ENSIASD Taroudant — Rapport Étudiants & Dossiers", title_style))

        # Sous-titre : TOUS les filtres actifs
        FILIERE_LABELS_PDF = {
            'SITCN': 'Ingénierie spécialisée en Cybersécurité (SITCN)',
            'IL': 'Développement Logiciel (IL)',
            'MGSI': "Management des Systèmes d'Information (MGSI)",
            'SDBDIA': 'Sciences des Données, Big Data & IA (SDBDIA)',
            'DEIS': 'Data Engineering and Intelligent Systems (DEIS)',
            'MIDIA': 'Master Ingénierie des Données et Intelligence Artificielle (MIDIA)',
            'MSSIC': 'Master Sécurité des Systèmes Intelligents et Cyberdéfense (MSSIC)',
        }
        STATUT_FILTER_LABELS = {
            'all': 'Tous', 'submitted': 'Complet', 'complete': 'Complet',
            'validated': 'Complet', 'incomplete': 'Incomplet', 'not_submitted': 'Pas déposé',
        }

        filiere_display = FILIERE_LABELS_PDF.get(filiere_filter, filiere_filter) if filiere_filter and filiere_filter != 'all' else 'Tous'
        niveau_display = NIVEAU_DISPLAY.get(niveau_filter, niveau_filter) if niveau_filter and niveau_filter != 'all' else 'Tous'
        statut_display = STATUT_FILTER_LABELS.get(status_filter, status_filter or 'Tous')

        subtitle_parts = [
            f"Filière : {filiere_display}",
            f"Niveau : {niveau_display}",
            f"Statut : {statut_display}",
        ]
        if search_filter:
            subtitle_parts.append(f'Recherche : "{search_filter}"')
        subtitle_parts.append(f"Export du {datetime.now().strftime('%d/%m/%Y')}")
        subtitle_parts.append(f"{len(students)} étudiant(s)")
        story.append(Paragraph(" · ".join(subtitle_parts), subtitle_style))
        
        # Trait bleu foncé
        line_table = Table([['']], colWidths=[page_width])
        line_table.setStyle(TableStyle([
            ('LINEABOVE', (0, 0), (-1, 0), 2, COLOR_HEADER_BG),
            ('TOPPADDING', (0, 0), (-1, 0), 0),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 15),
        ]))
        story.append(line_table)
        
        # Déterminer les numéros de section dynamiquement
        section_num = 1
        
        # Section 1 : Dossiers complets (si applicable)
        if show_complete:
            story.append(Paragraph(f"{section_num}. Dossiers complets", section_title_style))
            if complete:
                table = create_student_table(complete, False)
                if table:
                    story.append(table)
            else:
                story.append(Paragraph("Aucun étudiant", table_cell_style))
            story.append(Spacer(1, 15))
            section_num += 1
        
        # Section 2 : Dossiers incomplets (si applicable)
        if show_incomplete:
            story.append(Paragraph(f"{section_num}. Dossiers incomplets", section_title_style))
            if incomplete:
                table = create_student_table(incomplete, True)
                if table:
                    story.append(table)
            else:
                story.append(Paragraph("Aucun étudiant", table_cell_style))
            story.append(Spacer(1, 15))
            section_num += 1
        
        # Section 3 : Non déposés (si applicable)
        if show_not_submitted:
            story.append(Paragraph(f"{section_num}. Non déposés", section_title_style))
            if not_submitted:
                table = create_student_table(not_submitted, False)
                if table:
                    story.append(table)
            else:
                story.append(Paragraph("Aucun étudiant", table_cell_style))
        
        # Canvas avec pied de page numéroté correctement (Page X / total réel)
        from reportlab.pdfgen import canvas as _pdf_canvas

        class _FooterCanvas(_pdf_canvas.Canvas):
            def __init__(self, *args, **kwargs):
                """Initialise le générateur de PDF (ReportLab)."""
                super().__init__(*args, **kwargs)
                self._states = []

            def showPage(self):
                """Ajoute un saut de page au PDF."""
                self._states.append(dict(self.__dict__))
                self._startPage()

            def save(self):
                """Finalise et enregistre le PDF généré."""
                total = len(self._states)
                for state in self._states:
                    self.__dict__.update(state)
                    self._draw_footer(total)
                    super().showPage()
                super().save()

            def _draw_footer(self, total):
                """Dessine le pied de page (numéro de page) sur le PDF."""
                pw, _ = self._pagesize
                left = 15 * mm
                width = pw - 2 * 15 * mm
                self.setStrokeColor(COLOR_BORDER)
                self.setLineWidth(0.5)
                self.line(left, 15 * mm, left + width, 15 * mm)
                self.setFont('Helvetica', 10)
                self.setFillColor(COLOR_TEXT_GREY)
                self.drawString(left, 12 * mm, f"Export : {datetime.now().strftime('%d/%m/%Y')}")
                self.drawRightString(left + width, 12 * mm, f"Page {self._pageNumber} / {total}")

        doc.build(story, canvasmaker=_FooterCanvas)
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'etudiants_rapport_{datetime.now().strftime("%Y%m%d_%H%M")}.pdf'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

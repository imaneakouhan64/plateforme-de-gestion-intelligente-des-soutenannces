import os
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

class DocumentGenerator:
    """
    Générateur de documents officiels au format PDF (ReportLab) :
    - Convocation officielle pour étudiant et membres du jury
    - Procès-Verbal (PV) de délibération avec notes détaillées et mentions
    """

    @staticmethod
    def generate_pv_soutenance(soutenance_data: dict) -> BytesIO:
        """
        Génère le Procès-Verbal officiel de soutenance.
        soutenance_data: {
            'etudiant': '...',
            'cin': '...',
            'filiere': '...',
            'titre': '...',
            'date': '...',
            'salle': '...',
            'notes': [{'critere': '...', 'note': 18, 'max': 20, 'coefficient': 0.25}],
            'note_finale': 16.5,
            'mention': 'Très Bien',
            'jurys': [{'nom': '...', 'role': 'Encadrant pédagogique'}]
        }
        """
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
        styles = getSampleStyleSheet()
        story = []

        # En-tête officiel
        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Heading1'],
            fontSize=16,
            alignment=1,
            textColor=colors.HexColor('#1E3A8A'),
            spaceAfter=10
        )
        sub_style = ParagraphStyle(
            'SubStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=1,
            textColor=colors.gray,
            spaceAfter=15
        )

        story.append(Paragraph("<b>ROYAUME DU MAROC - UNIVERSITÉ IBN ZOHR</b>", sub_style))
        story.append(Paragraph("<b>ÉCOLE NATIONALE SUPÉRIEURE D'INTELLIGENCE ARTIFICIELLE ET SCIENCES DES DONNÉES</b>", sub_style))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#1E3A8A'), spaceAfter=15))
        story.append(Paragraph("PROCÈS-VERBAL DE DÉLIBÉRATION DE SOUTENANCE", title_style))
        story.append(Spacer(1, 10))

        # Infos Étudiant & Soutenance
        etudiant = soutenance_data.get('etudiant', 'N/A')
        filiere = soutenance_data.get('filiere', 'IL S7')
        titre = soutenance_data.get('titre', 'Projet de Fin d\'Études')
        date_s = soutenance_data.get('date', 'N/A')
        salle_s = soutenance_data.get('salle', 'N/A')

        info_data = [
            [Paragraph("<b>Candidat(e) :</b>", styles['Normal']), Paragraph(str(etudiant), styles['Normal'])],
            [Paragraph("<b>Filière / Niveau :</b>", styles['Normal']), Paragraph(str(filiere), styles['Normal'])],
            [Paragraph("<b>Intitulé du Sujet :</b>", styles['Normal']), Paragraph(str(titre), styles['Normal'])],
            [Paragraph("<b>Date & Salle :</b>", styles['Normal']), Paragraph(f"{date_s} - {salle_s}", styles['Normal'])]
        ]
        info_table = Table(info_data, colWidths=[140, 360])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(info_table)
        story.append(Spacer(1, 15))

        # Grille d'évaluation
        story.append(Paragraph("<b>Détail des Évaluations et Notes :</b>", styles['Heading3']))
        notes = soutenance_data.get('notes', [])
        notes_table_data = [["Critère d'évaluation", "Note / Barème"]]
        for n in notes:
            notes_table_data.append([n.get('critere', 'Critère'), f"{n.get('note', 0)} / {n.get('max', 20)}"])

        note_finale = soutenance_data.get('note_finale', 0.0)
        mention = soutenance_data.get('mention', 'Admis')
        notes_table_data.append(["NOTE FINALE GLOBALE", f"<b>{note_finale:.2f} / 20</b>"])
        notes_table_data.append(["RÉSULTAT / MENTION", f"<b>{mention}</b>"])

        nt = Table(notes_table_data, colWidths=[350, 150])
        nt.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E3A8A')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('ALIGN', (1,0), (1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#94A3B8')),
            ('BACKGROUND', (0,-2), (-1,-1), colors.HexColor('#E2E8F0')),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(nt)
        story.append(Spacer(1, 20))

        # Signatures du Jury
        story.append(Paragraph("<b>Membres du Jury et Signatures :</b>", styles['Heading3']))
        jurys = soutenance_data.get('jurys', [])
        jury_data = [["Rôle", "Nom et Prénom", "Signature"]]
        for j in jurys:
            jury_data.append([j.get('role', 'Jury'), j.get('nom', 'Professeur'), ""])

        if len(jury_data) == 1:
            jury_data.append(["Encadrant pédagogique", "................................", ""])
            jury_data.append(["Examinateur", "................................", ""])

        jt = Table(jury_data, colWidths=[160, 200, 140], rowHeights=[25] + [40]*(len(jury_data)-1))
        jt.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#475569')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#94A3B8')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(jt)

        doc.build(story)
        buffer.seek(0)
        return buffer

    @staticmethod
    def generate_plagiat_report(data: dict) -> BytesIO:
        """
        Génère le rapport PDF d'une analyse anti-plagiat.
        data: {
            'etudiant': '...', 'matricule': '...', 'filiere': '...',
            'rapport': '...', 'similarity': 12.5, 'originality': 87.5,
            'risk': 'low|medium|high', 'ai_score': 5.0,
            'chunks_analyzed': 10, 'chunks_with_matches': 2,
            'matches': [{'source': '...', 'similarity': 80.0, 'matched_text': '...'}]
        }
        """
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
        styles = getSampleStyleSheet()
        story = []

        title_style = ParagraphStyle(
            'PlagiatTitle', parent=styles['Heading1'], fontSize=16, alignment=1,
            textColor=colors.HexColor('#1E3A8A'), spaceAfter=10
        )
        sub_style = ParagraphStyle(
            'PlagiatSub', parent=styles['Normal'], fontSize=10, alignment=1,
            textColor=colors.gray, spaceAfter=15
        )

        story.append(Paragraph("<b>ROYAUME DU MAROC - UNIVERSITÉ IBN ZOHR</b>", sub_style))
        story.append(Paragraph("<b>ENSIASD TAROUDANT - SERVICE DE LUTTE CONTRE LE PLAGIAT</b>", sub_style))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#1E3A8A'), spaceAfter=15))
        story.append(Paragraph("RAPPORT D'ANALYSE ANTI-PLAGIAT", title_style))
        story.append(Spacer(1, 10))

        info_data = [
            [Paragraph("<b>Étudiant(e) :</b>", styles['Normal']), Paragraph(str(data.get('etudiant', 'N/A')), styles['Normal'])],
            [Paragraph("<b>Matricule / CIN :</b>", styles['Normal']), Paragraph(str(data.get('matricule', 'N/A')), styles['Normal'])],
            [Paragraph("<b>Filière :</b>", styles['Normal']), Paragraph(str(data.get('filiere', 'N/A')), styles['Normal'])],
            [Paragraph("<b>Document analysé :</b>", styles['Normal']), Paragraph(str(data.get('rapport', 'N/A')), styles['Normal'])],
        ]
        info_table = Table(info_data, colWidths=[140, 360])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#CBD5E1')),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(info_table)
        story.append(Spacer(1, 15))

        risk_labels = {'low': 'FAIBLE', 'medium': 'MOYEN', 'high': 'ÉLEVÉ'}
        risk = data.get('risk', 'low')
        scores_data = [
            ["Score de similarité", f"{data.get('similarity', 0):.1f} %"],
            ["Score d'originalité", f"{data.get('originality', 0):.1f} %"],
            ["Niveau de risque", risk_labels.get(risk, risk.upper())],
            ["Score IA suspecte", f"{data.get('ai_score', 0):.1f} %"],
            ["Fragments analysés", f"{data.get('chunks_analyzed', 0)} (dont {data.get('chunks_with_matches', 0)} avec correspondances)"],
        ]
        st = Table(scores_data, colWidths=[250, 250])
        st.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E3A8A')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#94A3B8')),
            ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#F1F5F9')),
            ('PADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(st)
        story.append(Spacer(1, 15))

        matches = data.get('matches', [])[:15]
        if matches:
            story.append(Paragraph("<b>Principales correspondances détectées :</b>", styles['Heading3']))
            mt_data = [["Source", "Similarité", "Extrait correspondant"]]
            for m in matches:
                excerpt = (m.get('matched_text') or m.get('text') or '')[:80]
                mt_data.append([
                    Paragraph(str(m.get('source', 'Inconnu'))[:40], styles['Normal']),
                    f"{m.get('similarity', 0):.0f} %",
                    Paragraph(excerpt, styles['Normal'])
                ])
            mt = Table(mt_data, colWidths=[110, 70, 320])
            mt.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#475569')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#94A3B8')),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('PADDING', (0,0), (-1,-1), 4),
            ]))
            story.append(mt)
        else:
            story.append(Paragraph("Aucune correspondance problématique détectée.", styles['Normal']))

        doc.build(story)
        buffer.seek(0)
        return buffer

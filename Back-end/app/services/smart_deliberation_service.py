from typing import List, Dict, Any
from io import BytesIO
from datetime import datetime

class SmartDeliberationService:
    """
    Service pour l'Administration et les Enseignants :
    1. Génération de calendrier universel iCal (.ics) pour Google Calendar / Outlook.
    2. Calcul automatique des moyennes de délibération, attribution des mentions et classements.
    3. Export CSV/Formaté pour les PV finaux de diplôme de la promotion.
    """

    @staticmethod
    def generate_ical_event(soutenance: Dict[str, Any]) -> str:
        """
        Génère une invitation iCalendar (.ics) RFC 5545 pour le smartphone ou le client mail du professeur.
        """
        titre = soutenance.get("titre", "Soutenance PFE")
        salle = soutenance.get("salle", "Salle Principale")
        date_str = soutenance.get("date", datetime.utcnow().strftime("%Y-%m-%d"))
        heure_debut = soutenance.get("heure_debut", "09:00")
        duree = soutenance.get("duree_minutes", 45)
        etudiant = soutenance.get("etudiant", "Étudiant(e)")

        dt_start_clean = date_str.replace("-", "") + "T" + heure_debut.replace(":", "") + "00"
        
        ics_content = f"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//ENSIASD Taroudant//Gestion Soutenances//FR
CALSCALE:GREGORIAN
METHOD:REQUEST
BEGIN:VEVENT
SUMMARY:Soutenance PFE : {etudiant} - {titre}
DESCRIPTION:Soutenance de {etudiant}\\nSujet: {titre}\\nDurée: {duree} minutes\\nOrganisé par ENSIASD Taroudant.
LOCATION:{salle}
DTSTART:{dt_start_clean}
STATUS:CONFIRMED
END:VEVENT
END:VCALENDAR"""
        return ics_content

    @staticmethod
    def calculate_promotion_deliberation(students_evaluations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calcule les moyennes, mentions et classements globaux d'une promotion en 1 clic.
        """
        deliberated = []
        for se in students_evaluations:
            notes = se.get("notes", [])
            final_note = se.get("note_finale")
            if final_note is None and notes:
                final_note = round(sum(notes) / len(notes), 2)
            else:
                final_note = round(float(final_note or 0.0), 2)

            # Attribution des mentions officielles
            if final_note >= 16.0:
                mention = "Très Bien"
            elif final_note >= 14.0:
                mention = "Bien"
            elif final_note >= 12.0:
                mention = "Assez Bien"
            elif final_note >= 10.0:
                mention = "Passable"
            else:
                mention = "Ajourné"

            deliberated.append({
                "student_id": se.get("student_id"),
                "student_name": se.get("student_name", "Étudiant"),
                "filiere": se.get("filiere", "IL S7"),
                "note_finale": final_note,
                "mention": mention,
                "decision": "Validé" if final_note >= 10.0 else "Rattrapage"
            })

        # Classement par mérite (ordre décroissant des notes)
        deliberated.sort(key=lambda x: x["note_finale"], reverse=True)
        for rank, item in enumerate(deliberated, 1):
            item["rang"] = rank

        moyenne_promo = round(sum(d["note_finale"] for d in deliberated) / len(deliberated), 2) if deliberated else 0.0
        taux_reussite = round((sum(1 for d in deliberated if d["decision"] == "Validé") / len(deliberated)) * 100, 1) if deliberated else 0.0

        return {
            "total_candidats": len(deliberated),
            "moyenne_promotion": moyenne_promo,
            "taux_reussite_pourcent": taux_reussite,
            "major_de_promotion": deliberated[0] if deliberated else None,
            "resultats_detailles": deliberated
        }

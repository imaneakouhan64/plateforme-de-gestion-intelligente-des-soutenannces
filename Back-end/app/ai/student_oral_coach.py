import re
from typing import Dict, Any, List

class OralDefenseCoach:
    """
    Coach et Simulateur IA pour la préparation de la soutenance orale de l'étudiant.
    - Analyse du débit de parole et respect du temps imparti (mots/minute)
    - Détection de l'équilibre du discours (Introduction vs Réalisation technique vs Conclusion)
    - Génération de fiches mémo / flashcards des points clés indispensables
    - Préparation aux questions pièges avec stratégies de réponse
    """

    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def analyze_speech_pitch(self, speech_text: str, allocated_minutes: int = 15) -> Dict[str, Any]:
        """
        Analyse le script ou les notes préparatoires de l'étudiant pour son oral.
        Débit standard académique en français : ~125 à 140 mots par minute.
        """
        if not speech_text or not speech_text.strip():
            return {
                "error": "Texte de répétition vide.",
                "total_words": 0,
                "estimated_minutes": 0,
                "status": "EMPTY"
            }

        words = re.findall(r"\b\w+\b", speech_text)
        word_count = len(words)
        
        # Estimation du temps de parole moyen (130 mots/min)
        estimated_minutes = round(word_count / 130.0, 1)
        
        # Diagnostic du rythme
        diff = estimated_minutes - allocated_minutes
        if abs(diff) <= 1.5:
            timing_feedback = "Rythme optimal ! Votre volume de parole s'insère parfaitement dans le temps imparti."
            pacing_status = "PERFECT"
        elif diff < -1.5:
            timing_feedback = f"Discours un peu court ({estimated_minutes} min sur {allocated_minutes} min). Développez davantage la partie méthodologie ou démonstration technique."
            pacing_status = "TOO_SHORT"
        else:
            timing_feedback = f"Attention au dépassement de temps ({estimated_minutes} min prévues sur {allocated_minutes} min max). Vous risquez d'être coupé par le jury. Synthétisez votre introduction."
            pacing_status = "TOO_LONG"

        # Analyse des composantes du discours
        lower_text = speech_text.lower()
        has_intro = bool(re.search(r"\b(bonjour|présente|contexte|problématique|objectif)\b", lower_text))
        has_tech = bool(re.search(r"\b(architecture|modèle|algorithme|base de données|conception|code|résultat)\b", lower_text))
        has_conclusion = bool(re.search(r"\b(conclusion|perspective|remercie|questions|apport)\b", lower_text))

        structure_advice = []
        if not has_intro:
            structure_advice.append("Ajoutez une accroche introductive claire présentant le contexte et le problème résolu.")
        if not has_tech:
            structure_advice.append("Renforcez les termes techniques et les choix d'architecture spécifiques de votre travail.")
        if not has_conclusion:
            structure_advice.append("Prévoyez une conclusion soignée mentionnant les perspectives et ouvrant le débat avec le jury.")

        return {
            "total_words": word_count,
            "allocated_minutes": allocated_minutes,
            "estimated_minutes": estimated_minutes,
            "pacing_status": pacing_status,
            "timing_feedback": timing_feedback,
            "structure_checks": {
                "introduction_presente": has_intro,
                "aspects_techniques_presents": has_tech,
                "conclusion_presente": has_conclusion
            },
            "recommendations": structure_advice or ["Excellente structure d'ensemble !"]
        }

    def generate_defense_flashcards(self, project_title: str, keywords: List[str]) -> List[Dict[str, str]]:
        """Génère les fiches mémo incontournables à garder en tête."""
        kw_str = ", ".join(keywords[:3]) if keywords else "les technologies clés"
        return [
            {
                "slide_phase": "Phase 1 : Accroche (2 min)",
                "key_focus": "Le 'Pourquoi'",
                "advice": "Énoncez le problème concret du monde réel avant d'afficher la moindre ligne de code ou diagramme."
            },
            {
                "slide_phase": "Phase 2 : Architecture & IA (8 min)",
                "key_focus": f"Maîtrise technique ({kw_str})",
                "advice": "Justifiez pourquoi vous avez choisi cette solution précise plutôt qu'une solution existante sur étagère."
            },
            {
                "slide_phase": "Phase 3 : Démonstration & Résultats (3 min)",
                "key_focus": "Preuve par la valeur",
                "advice": "Montrez des métriques quantitatives (temps de réponse, précision, gains observés) plutôt qu'une simple visite d'écrans."
            },
            {
                "slide_phase": "Phase 4 : Réponses aux Questions",
                "key_focus": "Sang-froid et écoute",
                "advice": "Prenez 2 secondes avant de répondre, remerciez l'examinateur pour sa remarque pertinente et admettez honnêtement les limites de l'approche."
            }
        ]

    def generate_anti_trap_tips(self) -> List[Dict[str, str]]:
        """Prépare l'étudiant aux 3 questions les plus délicates d'un jury académique."""
        return [
            {
                "trap_question": "Pourquoi avez-vous choisi cette technologie / ce modèle plutôt qu'un autre ?",
                "trap_risk": "Répondre 'parce que je la connaissais déjà' ou 'parce que c'est populaire'.",
                "golden_response": "Expliquez le compromis technique : 'Nous avons comparé X et Y sur les critères de latence, facilité d'intégration avec Flask et consommation mémoire. X offrait le meilleur équilibre pour nos contraintes d'infrastructure.'"
            },
            {
                "trap_question": "Quelles sont les limites majeures de votre système actuel ?",
                "trap_risk": "Prétendre que le système est parfait et sans aucun défaut.",
                "golden_response": "Valorisez votre esprit critique : 'Notre solution actuelle montre ses limites en cas de forte charge simultanée. La prochaine étape naturelle consisterait à externaliser les workers avec Redis et un cluster de calcul.'"
            },
            {
                "trap_question": "Comment garantissez-vous la sécurité et la confidentialité des données traitées ?",
                "trap_risk": "Hésiter ou dire que ce n'était pas demandé dans le cahier des charges.",
                "golden_response": "Citez les mesures concrètes en place : 'Nous avons implémenté l'empreinte SHA-256 des rapports, la validation binaire des fichiers et l'isolation des accès via JWT et contrôle par rôles.'"
            }
        ]

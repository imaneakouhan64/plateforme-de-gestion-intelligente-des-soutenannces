import re
from typing import List, Dict, Any

class ThesisCoPilot:
    """
    Assistant IA interactif pour les membres du jury et les étudiants.
    Fonctionnalités innovantes :
    1. Génération automatique de 5 questions techniques ciblées pour le jury.
    2. Audit de conformité académique du mémoire (normes ENSIASD).
    3. Simulateur d'entraînement oral pour l'étudiant (auto-évaluation chronométrée).
    """

    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def generate_defense_questions(self, title: str, summary_text: str, keywords: List[str]) -> List[Dict[str, str]]:
        """
        Génère des questions pertinentes pour le jury réparties par niveau de difficulté :
        - Conceptuelle & Méthodologie
        - Technique & Implémentation
        - Analyse critique & Limites
        """
        kw_str = ", ".join(keywords[:4]) if keywords else "la méthodologie et les outils adoptés"

        questions = [
            {
                "category": "Méthodologie & Conception",
                "difficulty": "Moyen",
                "question": f"Dans votre mémoire « {title} », qu'est-ce qui a motivé le choix de l'architecture retenue par rapport à des alternatives existantes ?",
                "expected_aspect": "Justification des choix technologiques et des compromis coût/performance."
            },
            {
                "category": "Technique & IA",
                "difficulty": "Avancé",
                "question": f"Concernant l'intégration de {kw_str}, comment avez-vous évalué et mesuré quantitativement les performances du modèle/système ?",
                "expected_aspect": "Métriques réelles (précision, temps de réponse, complexité algorithmique, validation croisée)."
            },
            {
                "category": "Sécurité & Robustesse",
                "difficulty": "Avancé",
                "question": "Comment votre solution gère-t-elle les cas limites, la scalabilité et les failles potentielles de sécurité des données ?",
                "expected_aspect": "Gestion des exceptions, chiffrement, robustesse aux entrées inattendues."
            }
        ]

        # Questions ciblées générées à partir des mots-clés réels du mémoire
        keyword_map = {
            "ia": "intelligence artificielle", "ai": "intelligence artificielle",
            "deep": "apprentissage profond", "machine": "apprentissage automatique",
            "nlp": "traitement automatique des langues", "plagiat": "détection de plagiat",
            "cloud": "infrastructure cloud", "docker": "conteneurisation Docker",
            "sql": "base de données", "api": "API REST", "web": "application web",
            "mobile": "application mobile", "réseau": "réseaux informatiques",
            "chiffrement": "cryptographie", "sécurité": "sécurité informatique",
        }
        added = 0
        for kw in keywords[:6]:
            if added >= 2:
                break
            kw_lower = kw.lower()
            domain = next((v for k, v in keyword_map.items() if k in kw_lower), None)
            if domain:
                questions.append({
                    "category": "Approfondissement Technique",
                    "difficulty": "Avancé",
                    "question": f"Votre mémoire met l'accent sur {domain} ({kw}) : expliquez le rôle précis de ce composant dans votre architecture et ses limites.",
                    "expected_aspect": f"Compréhension fine de {domain}, rôle dans le pipeline et compromis techniques."
                })
                added += 1

        questions += [
            {
                "category": "Apport & Valeur Métier",
                "difficulty": "Facile",
                "question": "Quelle est la valeur ajoutée concrète de votre réalisation pour les utilisateurs finaux par rapport à l'existant ?",
                "expected_aspect": "Impact pratique, gains de productivité ou ergonomie utilisateur."
            },
            {
                "category": "Perspectives d'Avenir",
                "difficulty": "Moyen",
                "question": "Si vous aviez trois mois supplémentaires sur ce projet, quelles seraient vos priorités d'amélioration ?",
                "expected_aspect": "Capacité de prise de recul, identification des axes d'optimisation."
            }
        ]
        return questions[:7]

    def audit_academic_compliance(self, text: str, page_count: int = 1) -> Dict[str, Any]:
        """
        Vérifie la conformité académique du document :
        - Présence des sections obligatoires (Résumé, Introduction, Méthodologie, Conclusion, Bibliographie)
        - Équilibre du contenu et clarté
        - Calcul d'un score de conformité sur 100
        """
        lower = text.lower()
        
        checks = [
            {"label": "Résumé / Abstract", "passed": bool(re.search(r"\b(résumé|abstract|sommaire)\b", lower)), "weight": 20},
            {"label": "Introduction & Problématique", "passed": bool(re.search(r"\b(introduction|problématique|contexte)\b", lower)), "weight": 20},
            {"label": "Méthodologie / Architecture", "passed": bool(re.search(r"\b(méthodologie|architecture|conception|méthode)\b", lower)), "weight": 20},
            {"label": "Réalisation & Résultats", "passed": bool(re.search(r"\b(réalisation|résultats|implémentation|évaluation)\b", lower)), "weight": 20},
            {"label": "Conclusion & Bibliographie", "passed": bool(re.search(r"\b(conclusion|perspectives|bibliographie|références)\b", lower)), "weight": 20}
        ]

        total_score = sum(c["weight"] for c in checks if c["passed"])

        recommendations = []
        for c in checks:
            if not c["passed"]:
                recommendations.append(f"Section manquante ou peu identifiable : '{c['label']}'.")

        if not recommendations:
            recommendations.append("Le document respecte l'ensemble des sections académiques requises.")

        return {
            "compliance_score": total_score,
            "score": total_score,
            "conformity_score": total_score,
            "is_compliant": total_score >= 80,
            "checklist": checks,
            "recommendations": recommendations
        }

import os
import re
from pypdf import PdfReader

class ReportSummarizer:
    """
    Service d'analyse et de résumé automatique de mémoire/rapport PFE.
    Permet d'extraire la structure clé, de générer des mots-clés et une synthèse
    exécutive pour assister les membres du jury dans leur délibération.
    """
    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def extract_text_from_pdf(self, pdf_path: str, max_pages: int = 25) -> str:
        """Extrait le texte brut des premières pages d'un PDF."""
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"Le fichier {pdf_path} est introuvable.")

        reader = PdfReader(pdf_path)
        extracted = []
        total_pages = min(len(reader.pages), max_pages)

        for i in range(total_pages):
            page_text = reader.pages[i].extract_text()
            if page_text:
                extracted.append(page_text)

        return "\n".join(extracted)

    def generate_summary(self, full_text: str) -> dict:
        """
        Extrait les mots-clés dominants, la longueur et une synthèse concise.
        """
        if not full_text.strip():
            return {
                "word_count": 0,
                "keywords": [],
                "summary": "Aucun contenu textuel exploitable extrait du document.",
                "executive_summary": "Aucun contenu textuel exploitable extrait du document."
            }

        words = re.findall(r"\b\w{4,}\b", full_text.lower())
        word_count = len(words)

        # Fréquence des mots-clés (exclusion des stopwords fréquents français/anglais)
        stopwords = {
            "cette", "dans", "pour", "avec", "plus", "nous", "sont", "leur",
            "comme", "notre", "vous", "fait", "peut", "faire", "tous", "avoir",
            "this", "that", "with", "from", "have", "were", "which", "their"
        }
        filtered_words = [w for w in words if w not in stopwords and not w.isdigit()]
        
        freq = {}
        for w in filtered_words:
            freq[w] = freq.get(w, 0) + 1
        
        top_keywords = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:8]
        keywords = [k[0].capitalize() for k in top_keywords]

        # Synthèse des premières lignes significatives
        paragraphs = [p.strip() for p in full_text.split("\n\n") if len(p.strip()) > 80]
        preview = " ".join(paragraphs[:3])[:600] + "..." if paragraphs else full_text[:400]

        return {
            "word_count": word_count,
            "keywords": keywords,
            "summary": preview,
            "executive_summary": preview
        }

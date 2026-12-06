import re
import numpy as np

class SmartJuryMatcher:
    """
    Système d'appariement intelligent des Jurys et Sujets de soutenance.
    Utilise l'analyse sémantique vectorielle (Sentence-Transformers / Hugging Face)
    avec un fallback TF-IDF pour garantir 100% de disponibilité sans latence.
    """
    _instance = None
    _model = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        try:
            from sentence_transformers import SentenceTransformer
            # Modèle multilingue (FR/EN/AR) pour un matching sémantique fiable
            self._model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
            self.model_loaded = True
        except Exception:
            self._model = None
            self.model_loaded = False

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        text = text.lower()
        text = re.sub(r"[^\w\sà-ÿ]", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def rank_professors_for_topic(self, topic_title: str, topic_abstract: str, professors: list) -> list:
        """
        Classe les professeurs selon leur compatibilité thématique avec le sujet.
        professors: list de dict [{"id": 1, "name": "Dr. X", "speciality": "Deep Learning NLP", "bio": "..."}]
        """
        if not professors:
            return []

        subject_text = self._clean_text(f"{topic_title} {topic_abstract}")

        # 1. Utilisation du modèle HuggingFace si disponible
        if self._model and self.model_loaded:
            try:
                subject_emb = self._model.encode(subject_text, convert_to_tensor=True)
                prof_texts = [
                    self._clean_text(f"{p.get('speciality', '')} {p.get('bio', '')}") or "généraliste"
                    for p in professors
                ]
                prof_embs = self._model.encode(prof_texts, convert_to_tensor=True)
                
                from sentence_transformers import util
                similarities = util.cos_sim(subject_emb, prof_embs)[0].tolist()

                results = []
                for idx, score in enumerate(similarities):
                    p_data = dict(professors[idx])
                    p_data["matching_score"] = round(float(score) * 100, 2)
                    results.append(p_data)

                results.sort(key=lambda x: x["matching_score"], reverse=True)
                return results
            except Exception:
                pass

        # 2. Fallback robuste via TF-IDF Cosine Similarity
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        prof_texts = [
            self._clean_text(f"{p.get('speciality', '')} {p.get('bio', '')}") or "informatique"
            for p in professors
        ]
        all_docs = [subject_text] + prof_texts
        
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2))
            tfidf_matrix = vec.fit_transform(all_docs)
            cos_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()

            results = []
            for idx, score in enumerate(cos_sim):
                p_data = dict(professors[idx])
                p_data["matching_score"] = round(float(score) * 100, 2)
                results.append(p_data)

            results.sort(key=lambda x: x["matching_score"], reverse=True)
            return results
        except Exception:
            for p in professors:
                p["matching_score"] = 50.0
            return professors

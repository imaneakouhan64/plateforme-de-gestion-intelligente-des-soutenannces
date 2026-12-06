import re
import aiohttp
from typing import List, Dict, Any
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np
from difflib import SequenceMatcher

try:
    from app.ai.llm_client import generate_text, llm_available
except ImportError:
    generate_text = None
    llm_available = lambda: False


class PlagiarismDetector:
    """Détecteur de plagiat simplifié sans dépendances ML lourdes."""

    def __init__(self):
        """Initialise le détecteur : vectoriseur TF-IDF et détection IA via Gemini."""
        print("Initialisation du Detecteur de Plagiat (mode simplifie)")

        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 3),
            max_features=5000,
            stop_words="english"
        )

        self.stats = {
            "semantic_checks": 0,
            "web_checks": 0,
            "matches_found": 0,
            "errors": 0
        }

        # Détection IA via Gemini si la clé API est configurée
        self.has_ai_detector = llm_available() if llm_available else False

        print("Detecteur simplifie pret")

    def preprocess(self, text: str) -> str:
        """Nettoie le texte (minuscules, suppression ponctuation) avant comparaison."""
        text = text.lower()
        text = re.sub(r"[^\w\sà-ÿ]", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def calculate_similarity(self, text1: str, text2: str) -> float:
        """Calcul de similarité basé sur TF-IDF, Jaccard et SequenceMatcher."""
        self.stats["semantic_checks"] += 1

        t1 = self.preprocess(text1[:800])
        t2 = self.preprocess(text2[:800])

        if not t1 or not t2:
            return 0.0

        # TF-IDF similarity
        try:
            tfidf = self.vectorizer.fit_transform([t1, t2])
            tfidf_sim = (tfidf[0] @ tfidf[1].T).toarray()[0][0]
        except Exception:
            tfidf_sim = 0

        # Jaccard similarity
        words1, words2 = set(t1.split()), set(t2.split())
        jaccard = len(words1 & words2) / len(words1 | words2) if words1 else 0

        # SequenceMatcher (plus précis pour les textes similaires)
        seq_sim = SequenceMatcher(None, t1, t2).ratio()

        # Combinaison pondérée
        return round(0.4 * tfidf_sim + 0.3 * jaccard + 0.3 * seq_sim, 4)

    def calculate_internal_similarity(self, text1: str, text2: str) -> float:
        """Calcul de similarité entre deux rapports (plagiat interne)."""
        self.stats["semantic_checks"] += 1

        t1 = self.preprocess(text1[:1000])
        t2 = self.preprocess(text2[:1000])

        if not t1 or not t2:
            return 0.0

        # Utiliser SequenceMatcher pour une comparaison plus précise
        seq_sim = SequenceMatcher(None, t1, t2).ratio()

        # TF-IDF pour les mots clés
        try:
            tfidf = self.vectorizer.fit_transform([t1, t2])
            tfidf_sim = (tfidf[0] @ tfidf[1].T).toarray()[0][0]
        except Exception:
            tfidf_sim = 0

        # Jaccard pour les mots
        words1, words2 = set(t1.split()), set(t2.split())
        jaccard = len(words1 & words2) / len(words1 | words2) if words1 else 0

        return round(0.5 * seq_sim + 0.3 * tfidf_sim + 0.2 * jaccard, 4)

    def calculate_ai_score(self, text: str) -> Dict[str, Any]:
        """Estime la probabilité que le texte soit généré par IA via Gemini."""
        if not self.has_ai_detector or generate_text is None or len(text.split()) < 100:
            return {"ai_score": 0, "risk": "none"}

        sample = text[:12000]
        prompt = (
            "Tu es un expert en détection de texte généré par intelligence artificielle. "
            "Analyse l'extrait suivant d'un rapport académique et évalue la probabilité "
            "qu'il ait été généré par une IA (ChatGPT, Gemini, etc.) plutôt qu'écrit par un humain.\n\n"
            "Critères : uniformité du style, formules génériques, absence d'opinions personnelles, "
            "structure trop parfaite, vocabulaire prévisible.\n\n"
            f"EXTRAIT :\n{sample}\n\n"
            'Réponds UNIQUEMENT en JSON : {"ai_score": <entier 0-100>, "confidence": "<low|medium|high>", "reason": "<explication courte en français>"}'
        )

        try:
            raw = generate_text(
                prompt=prompt,
                system_instruction="Tu es un détecteur de contenu IA. Réponds uniquement en JSON valide.",
                temperature=0.1,
                max_output_tokens=512,
                json_mode=True,
                timeout_retries=1,
            )
            if not raw:
                return {"ai_score": 0, "risk": "unknown"}

            import json
            data = json.loads(raw)
            score = max(0, min(100, int(data.get("ai_score", 0))))
            risk = "high" if score > 70 else "medium" if score > 40 else "low"
            return {
                "ai_score": score,
                "confidence": data.get("confidence", "medium"),
                "reason": data.get("reason", ""),
                "risk": risk,
            }
        except Exception:
            return {"ai_score": 0, "risk": "unknown"}

    async def _search_semantic_scholar(
            self, query: str, session: aiohttp.ClientSession
    ) -> List[Dict]:
        """Recherche des articles similaires sur Semantic Scholar."""
        self.stats["web_checks"] += 1
        url = "https://api.semanticscholar.org/graph/v1/paper/search"

        params = {
            "query": query[:200],
            "limit": 5,
            "fields": "title,abstract,url"
        }

        results = []

        try:
            async with session.get(url, params=params, timeout=15) as r:
                if r.status != 200:
                    return results

                data = await r.json()

                for paper in data.get("data", []):
                    abstract = paper.get("abstract")
                    if not abstract:
                        continue

                    sim = self.calculate_similarity(query, abstract)
                    if sim > 0.15:  # Seuil plus bas pour plus de résultats
                        results.append({
                            "title": paper.get("title"),
                            "url": paper.get("url"),
                            "similarity": sim,
                            "source": "Semantic Scholar"
                        })
                        self.stats["matches_found"] += 1

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Erreur Semantic Scholar: {e}")

        return results

    async def _search_crossref(
            self, query: str, session: aiohttp.ClientSession
    ) -> List[Dict]:
        """Recherche des publications similaires sur CrossRef."""
        url = "https://api.crossref.org/works"
        params = {"query": query[:200], "rows": 5}
        results = []

        try:
            async with session.get(url, params=params, timeout=15) as r:
                if r.status != 200:
                    return results

                items = (await r.json()).get("message", {}).get("items", [])

                for item in items:
                    title = " ".join(item.get("title", []))
                    sim = self.calculate_similarity(query, title)

                    if sim > 0.15:  # Seuil plus bas
                        results.append({
                            "title": title,
                            "url": item.get("URL"),
                            "similarity": sim,
                            "source": "CrossRef"
                        })
                        self.stats["matches_found"] += 1

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Erreur CrossRef: {e}")

        return results

    async def _search_arxiv(
            self, query: str, session: aiohttp.ClientSession
    ) -> List[Dict]:
        """Recherche sur arXiv pour les papers techniques."""
        self.stats["web_checks"] += 1
        url = "http://export.arxiv.org/api/query"
        params = {
            "search_query": f"all:{query[:100]}",
            "start": 0,
            "max_results": 5,
            "sortBy": "relevance"
        }

        results = []

        try:
            async with session.get(url, params=params, timeout=15) as r:
                if r.status != 200:
                    return results

                text = await r.text()
                # Parser le XML de arXiv
                import xml.etree.ElementTree as ET
                root = ET.fromstring(text)

                ns = {'atom': 'http://www.w3.org/2005/Atom'}
                for entry in root.findall('.//atom:entry', ns):
                    title_elem = entry.find('atom:title', ns)
                    link_elem = entry.find('atom:link', ns)
                    summary_elem = entry.find('atom:summary', ns)

                    if title_elem is not None and summary_elem is not None:
                        title = title_elem.text.strip().replace('\n', ' ')
                        summary = summary_elem.text.strip()
                        url = link_elem.get('href') if link_elem is not None else None

                        sim = self.calculate_similarity(query, summary)
                        if sim > 0.15:
                            results.append({
                                "title": title,
                                "url": url,
                                "similarity": sim,
                                "source": "arXiv"
                            })
                            self.stats["matches_found"] += 1

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Erreur arXiv: {e}")

        return results

    async def check_web_source(
            self, text_chunk: str, session: aiohttp.ClientSession, chunk_index: int = -1
    ) -> List[Dict]:
        """Compare un extrait à une source web et retourne le score de similarité."""
        if len(text_chunk.strip()) < 50:
            return []

        results = []
        # Rechercher sur plusieurs sources
        semantic_results = await self._search_semantic_scholar(text_chunk, session)
        crossref_results = await self._search_crossref(text_chunk, session)
        arxiv_results = await self._search_arxiv(text_chunk, session)

        for res in semantic_results + crossref_results + arxiv_results:
            res['chunk_index'] = chunk_index
            res['query_text'] = text_chunk[:500]
            res['matched_text'] = res.get('title', '')[:200]
            res['original_text'] = text_chunk[:200]
            res['score'] = round(res.get('similarity', 0) * 100, 2)

        results = semantic_results + crossref_results + arxiv_results

        unique = {}
        for r in results:
            if r.get("url"):
                if r["url"] not in unique or r["similarity"] > unique[r["url"]]["similarity"]:
                    unique[r["url"]] = r

        sorted_results = sorted(
            unique.values(),
            key=lambda x: x["similarity"],
            reverse=True
        )[:5]

        return sorted_results

    def check_internal_plagiarism(self, text1: str, text2: str, source_name: str = "Rapport interne") -> Dict:
        """Compare deux textes pour détecter le plagiat interne."""
        sim = self.calculate_internal_similarity(text1, text2)

        if sim > 0.3:  # Seuil pour le plagiat interne
            return {
                "title": f"Similarité avec {source_name}",
                "url": "#internal",
                "similarity": sim,
                "source": "Interne",
                "score": round(sim * 100, 2),
                "chunk_index": -1,
                "query_text": text1[:500],
                "matched_text": text2[:200],
                "original_text": text1[:200]
            }
        return None

    def get_stats(self) -> Dict:
        """Retourne les statistiques du détecteur (recherches, correspondances, erreurs)."""
        return self.stats.copy()

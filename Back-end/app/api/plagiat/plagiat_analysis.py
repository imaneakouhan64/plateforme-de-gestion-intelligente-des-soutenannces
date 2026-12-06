import os
import re
import sys
import asyncio
import numpy as np
import aiohttp
from datetime import datetime
from typing import List, Dict
import pdfplumber
from sqlalchemy.exc import SQLAlchemyError

current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(os.path.dirname(current_dir))
sys.path.insert(0, root_dir)

from flask import Blueprint, jsonify, request, send_file, current_app
from flask_jwt_extended import jwt_required
from ...utils.security import admin_or_teacher_only
from ...tasks import submit_task
from sqlalchemy.orm import joinedload
from ...models import db, Rapport, PlagiatAnalysis, PlagiatMatch, User, Student

try:
    import docx
except ImportError:
    docx = None

try:
    # Essayer d'abord la version simplifiée (sans dépendances ML lourdes)
    from .plagiarism_detector_simple import PlagiarismDetector
    detector = None
    _detector_init_attempted = False

    def get_detector():
        """Initialisation paresseuse du détecteur de plagiat."""
        global detector, _detector_init_attempted
        if detector is not None:
            return detector
        if _detector_init_attempted:
            return None
        _detector_init_attempted = True
        try:
            detector = PlagiarismDetector()
            return detector
        except Exception as e:
            print(f"❌ Échec initialisation détecteur plagiat simplifié : {e}")
            return None
except ImportError as e:
    detector = None
    _detector_init_attempted = True

    def get_detector():
        """Retourne l'instance unique du détecteur de plagiat (initialisation paresseuse)."""
        return None

plagiat_analysis_bp = Blueprint("plagiat_analysis", __name__, url_prefix="/api/plagiat")


def extract_text_from_file(filepath: str) -> str:
    """Extrait le texte d'un fichier (PDF, DOCX, TXT)."""
    # Le storage_path est relatif au dossier Back-end (ex: app/uploads/rapports/fichier.pdf)
    # On doit résoudre vers Back-end/app/uploads/...

    if os.path.isabs(filepath):
        absolute_filepath = filepath
    else:
        # filepath = "app/uploads/rapports/fichier.pdf"
        # On veut : Back-end/app/uploads/rapports/fichier.pdf
        # root_dir = Back-end/app (car current_dir = Back-end/app/api/plagiat)
        # Donc on enlève le préfixe "app/" du filepath
        if filepath.startswith('app/'):
            relative_path = filepath[4:]  # Enlève "app/"
            absolute_filepath = os.path.join(root_dir, relative_path)
        else:
            absolute_filepath = os.path.join(root_dir, filepath)

    absolute_filepath = absolute_filepath.replace('/', os.path.sep).replace('\\', os.path.sep)

    if not os.path.exists(absolute_filepath):
        # Essayer avec le chemin original
        absolute_filepath = os.path.join(os.path.dirname(root_dir), filepath)
        absolute_filepath = absolute_filepath.replace('/', os.path.sep).replace('\\', os.path.sep)

    if not os.path.exists(absolute_filepath):
        return ""

    try:
        if absolute_filepath.endswith('.pdf'):
            full_text = ""
            with pdfplumber.open(absolute_filepath) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        full_text += page_text + "\n"
            return full_text.strip()
        elif absolute_filepath.endswith('.docx'):
            if docx is None:
                raise ImportError("python-docx est requis pour les fichiers .docx")
            doc = docx.Document(absolute_filepath)
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            return '\n'.join(paragraphs)
        elif absolute_filepath.endswith('.txt'):
            with open(absolute_filepath, 'r', encoding='utf-8') as f:
                return f.read().strip()
        else:
            return ""
    except Exception as e:
        import traceback
        print(f"Erreur extraction texte {absolute_filepath}: {e}")
        return ""


def count_syllables(word: str) -> int:
    """Compte le nombre de syllabes d'un mot (pour la lisibilité)."""
    word = word.lower()
    vowels = "aeiouyàâéèêëîïôùûüÿ"
    count = 0
    prev_char_vowel = False
    for char in word:
        is_vowel = char in vowels
        if is_vowel and not prev_char_vowel:
            count += 1
        prev_char_vowel = is_vowel
    return max(1, count)


def calculate_text_stats(text: str) -> Dict:
    """Calcule les statistiques textuelles : mots, phrases, paragraphes, score de lisibilité."""
    words = text.split()
    sentences = [s.strip() for s in re.split(r'[.!?]', text) if s.strip()]
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
    unique_words = len(set(words))

    syllables = sum(count_syllables(word) for word in words) or 1
    words_count = len(words) or 1
    sentences_count = len(sentences) or 1
    readability = 206.835 - 1.015 * (words_count / sentences_count) - 84.6 * (syllables / words_count)
    readability = max(0, min(100, readability))

    return {
        "total_words": words_count,
        "total_characters": len(text),
        "total_sentences": sentences_count,
        "total_paragraphs": len(paragraphs),
        "unique_words": unique_words,
        "readability_score": round(readability, 2)
    }


def chunk_text_intelligently(text: str, max_chunks: int = 25) -> List[str]:
    """Découpe le texte en morceaux cohérents pour l'analyse de plagiat."""
    chunks = []
    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]

    for para in paragraphs:
        words = para.split()
        if len(words) <= 150:
            chunks.append(para)
        else:
            sentences = re.split(r'(?<=[.!?])\s+', para)
            current_chunk = []
            current_words = 0
            for sentence in sentences:
                sentence_words = sentence.split()
                if len(sentence_words) < 3:
                    continue
                if current_words + len(sentence_words) <= 100 and len(current_chunk) < 5:
                    current_chunk.append(sentence)
                    current_words += len(sentence_words)
                else:
                    if current_chunk:
                        chunks.append(' '.join(current_chunk))
                    current_chunk = [sentence]
                    current_words = len(sentence_words)
                if len(chunks) >= max_chunks:
                    break
            if current_chunk and len(chunks) < max_chunks:
                chunks.append(' '.join(current_chunk))
        if len(chunks) >= max_chunks:
            break

    if len(chunks) < 10:
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip() and len(s.split()) >= 5]
        for sentence in sentences:
            if len(chunks) >= max_chunks:
                break
            chunks.append(sentence)

    return chunks[:max_chunks]


async def analyze_single_rapport(rapport, student, analysis_obj: PlagiatAnalysis = None) -> Dict:
    """Analyse un rapport : plagiat interne + web + score IA Gemini, puis persiste les matches."""
    detector = get_detector()
    if detector is None:
        raise RuntimeError("Le détecteur de plagiat n'a pas pu être initialisé. Vérifiez que les dépendances sont installées.")

    try:
        text_content = extract_text_from_file(rapport.storage_path)

        if not text_content or len(text_content) < 50:
            return {
                "similarity": 0,
                "originality": 100,
                "risk": "none",
                "ai_score": 0,
                "sources": [],
                "note": "Document vide ou trop court (<50 caractères)",
                "chunks_analyzed": 0,
                "chunks_with_matches": 0
            }

        chunks = chunk_text_intelligently(text_content)
        all_matches_data = []

        if analysis_obj:
            try:
                PlagiatMatch.query.filter_by(analysis_id=analysis_obj.id).delete()
                # Commit (pas juste flush) : libère le verrou d'écriture SQLite
                # pendant toute la durée des recherches web, sinon les autres
                # threads (ex: enregistrement des tâches async) sont bloqués.
                db.session.commit()
            except Exception as e:
                db.session.rollback()

        # Détection de plagiat interne : comparer avec les autres rapports
        try:
            other_rapports = Rapport.query.filter(Rapport.id != rapport.id).all()
            for other_rapport in other_rapports[:10]:  # Limiter à 10 autres rapports pour performance
                other_text = extract_text_from_file(other_rapport.storage_path)
                if other_text and len(other_text) > 100:
                    internal_match = detector.check_internal_plagiarism(
                        text_content, other_text, f"Rapport de {other_rapport.author.name if other_rapport.author else 'autre'}"
                    )
                    if internal_match:
                        all_matches_data.append({
                            'text': internal_match['query_text'],
                            'source_url': internal_match['url'],
                            'similarity': internal_match['similarity'],
                            'score': internal_match['score'],
                            'source': internal_match['source'],
                            'matched_text': internal_match['matched_text'],
                            'original_text': internal_match['original_text'],
                            'page': 1,
                            'chunk_index': -1,
                        })
        except Exception as e:
            print(f"Erreur détection plagiat interne: {e}")

        async with aiohttp.ClientSession() as session:
            tasks = []
            for i, chunk in enumerate(chunks):
                if len(chunk.split()) >= 5:
                    tasks.append(detector.check_web_source(chunk, session, i))

            results = await asyncio.gather(*tasks, return_exceptions=True)

            matches_found_count = 0
            matches_saved_count = 0

            for i, sources in enumerate(results):
                if isinstance(sources, Exception):
                    continue

                if isinstance(sources, list) and sources:
                    matches_found_count += 1
                    for source in sources:
                        similarity = source.get('similarity', 0)
                        similarity_percent = round(similarity * 100, 2)

                        if similarity_percent > 5:
                            match_data = {
                                'text': source.get('query_text', chunks[i])[:500],
                                'source_url': source.get('url', ''),
                                'similarity': similarity_percent,
                                'score': source.get('score', 0),
                                'source': source.get('source', 'Web'),
                                'matched_text': source.get('matched_text', ''),
                                'original_text': source.get('original_text', ''),
                                'page': i + 1,
                                'chunk_index': i,
                            }
                            all_matches_data.append(match_data)

                            if analysis_obj:
                                try:
                                    match_obj = PlagiatMatch(
                                        analysis_id=analysis_obj.id,
                                        text=match_data['text'][:1000],
                                        source_url=match_data['source_url'][:500],
                                        source=match_data['source'][:100],
                                        score=match_data['score'],
                                        similarity=match_data['similarity'],
                                        matched_text=match_data['matched_text'][:1000],
                                        original_text=match_data['original_text'][:1000],
                                        page=match_data['page'],
                                        chunk_index=match_data['chunk_index']
                                    )
                                    db.session.add(match_obj)
                                    matches_saved_count += 1

                                    if matches_saved_count % 10 == 0:
                                        db.session.flush()

                                except Exception as e:
                                    db.session.rollback()

        # Sauvegarder les matches internes dans la base de données
        if analysis_obj:
            try:
                for match_data in all_matches_data:
                    if match_data.get('source') == 'Interne':
                        match_obj = PlagiatMatch(
                            analysis_id=analysis_obj.id,
                            text=match_data['text'][:1000],
                            source_url=match_data['source_url'][:500],
                            source=match_data['source'][:100],
                            score=match_data['score'],
                            similarity=match_data['similarity'],
                            matched_text=match_data['matched_text'][:1000],
                            original_text=match_data['original_text'][:1000],
                            page=match_data['page'],
                            chunk_index=match_data['chunk_index']
                        )
                        db.session.add(match_obj)
                        matches_saved_count += 1
                db.session.flush()
            except Exception as e:
                db.session.rollback()

        if analysis_obj and matches_saved_count > 0:
            try:
                db.session.flush()
            except Exception as e:
                db.session.rollback()

        ai_result = detector.calculate_ai_score(text_content) if detector.has_ai_detector else {"ai_score": 0,
                                                                                                "risk": "none"}
        ai_score = ai_result.get('ai_score', 0)

        if all_matches_data:
            similarity_score = max(m['similarity'] for m in all_matches_data)
            avg_similarity = round(np.mean([m['similarity'] for m in all_matches_data]), 2)
        else:
            similarity_score = 0
            avg_similarity = 0

        originality_score = round(100 - similarity_score, 2)

        if similarity_score > 60 or ai_score > 70:
            risk = "high"
        elif similarity_score > 30 or ai_score > 40:
            risk = "medium"
        elif similarity_score > 15 or ai_score > 20:
            risk = "low"
        else:
            risk = "none"

        text_stats = calculate_text_stats(text_content)

        return {
            "student": student.name,
            "rapport": rapport.filename,
            "similarity": similarity_score,
            "originality": originality_score,
            "risk": risk,
            "sources": all_matches_data,
            "ai_score": round(ai_score, 2),
            "chunks_analyzed": len(chunks),
            "chunks_with_matches": matches_found_count,
            "avg_similarity": avg_similarity,
            "matches_saved": matches_saved_count,
            # Stats textuelles
            "word_count": text_stats.get("total_words", 0),
            "unique_words": text_stats.get("unique_words", 0),
            "character_count": text_stats.get("total_characters", 0),
            "paragraph_count": text_stats.get("total_paragraphs", 0),
            "readability_score": text_stats.get("readability_score", 0)
        }

    except Exception as e:
        import traceback
        return {
            "student": student.name,
            "rapport": rapport.filename,
            "similarity": 0,
            "originality": 100,
            "risk": "none",
            "sources": [],
            "ai_score": 0,
            "error": str(e),
            "chunks_analyzed": 0,
            "chunks_with_matches": 0
        }


@plagiat_analysis_bp.route("/analyze_all", methods=["POST"])
@jwt_required()
@admin_or_teacher_only
def analyze_all_reports():
    """Analyse tous les rapports en tâche de fond (peut durer plusieurs minutes)."""
    app = current_app._get_current_object()

    def _job():
        """Tâche de fond : exécute l'analyse de tous les rapports."""
        with app.app_context():
            try:
                rapports = Rapport.query.all()
                results = []

                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                for idx, rapport in enumerate(rapports):
                    try:
                        student = User.query.get(rapport.auteur_id)
                        if not student:
                            continue

                        analysis = PlagiatAnalysis.query.filter_by(rapport_id=rapport.id).first()
                        if not analysis:
                            analysis = PlagiatAnalysis(rapport_id=rapport.id)
                            db.session.add(analysis)
                            db.session.flush()

                        res = loop.run_until_complete(analyze_single_rapport(rapport, student, analysis_obj=analysis))
                        results.append(res)

                        analysis.similarity_score = res["similarity"]
                        analysis.originality_score = res["originality"]
                        analysis.risk_level = res["risk"]
                        analysis.total_matches = len(res.get("sources", []))
                        analysis.sources_count = len(res.get("sources", []))
                        analysis.status = "completed"
                        analysis.analyzed_at = datetime.utcnow()
                        analysis.ai_score = res.get("ai_score", 0)
                        analysis.chunks_analyzed = res.get("chunks_analyzed", 0)
                        analysis.chunks_with_matches = res.get("chunks_with_matches", 0)
                        # Save detailed stats
                        analysis.word_count = res.get("word_count", 0)
                        analysis.unique_words = res.get("unique_words", 0)
                        analysis.character_count = res.get("character_count", 0)
                        analysis.paragraph_count = res.get("paragraph_count", 0)
                        analysis.readability_score = res.get("readability_score", 0)

                        # Commit après chaque rapport : résultats visibles progressivement
                        db.session.commit()
                    except Exception as e:
                        db.session.rollback()
                        print(f"[analyze_all] Erreur sur rapport {rapport.id}: {e}")
                        results.append({"error": str(e), "rapport_id": rapport.id})

                successful = [r for r in results if 'error' not in r]
                avg_similarity = round(np.mean([r['similarity'] for r in successful]) if successful else 0, 2)
                avg_originality = round(np.mean([r['originality'] for r in successful]) if successful else 100, 2)

                return {
                    "results": results,
                    "statistics": {
                        "total_rapports": len(rapports),
                        "analyses_reussies": len(successful),
                        "average_similarity": avg_similarity,
                        "average_originality": avg_originality
                    },
                    "status": "completed"
                }

            except SQLAlchemyError as e:
                db.session.rollback()
                return {"error": "Erreur de base de données lors de l'analyse multiple: " + str(e), "status": "error"}
            except Exception as e:
                return {"error": str(e), "status": "error"}

    task_id = submit_task(_job)
    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": "pending",
        "poll_url": f"/api/ai/tasks/{task_id}",
        "message": "Analyse de tous les rapports lancée en arrière-plan..."
    }), 202


@plagiat_analysis_bp.route("/analyze/<int:rapport_id>", methods=["POST"])
@jwt_required()
@admin_or_teacher_only
def analyze_single(rapport_id):
    """Endpoint : analyse un seul rapport (synchrone, avec option force=true)."""
    try:
        rapport = Rapport.query.get_or_404(rapport_id)
        student = User.query.get(rapport.auteur_id)

        if not student:
            return jsonify({"error": "Étudiant non trouvé", "status": "error"}), 404

        # Permet de forcer la ré-analyse via ?force=true ou {"force": true}
        force = request.args.get("force", "").lower() == "true"
        if not force:
            try:
                body = request.get_json(silent=True) or {}
                force = bool(body.get("force"))
            except Exception:
                force = False

        analysis = PlagiatAnalysis.query.filter_by(rapport_id=rapport.id).first()

        if not force and analysis and analysis.status == "completed" and analysis.analyzed_at is not None:
            formatted_date = analysis.analyzed_at.strftime('%Y-%m-%d %H:%M:%S')

            return jsonify({
                "analysis": {
                    "similarity": analysis.similarity_score,
                    "originality": analysis.originality_score,
                    "risk": analysis.risk_level,
                    "rapport": rapport.filename,
                    "student": student.name
                },
                "status": "already_completed",
                "message": f"Rapport déjà analysé ({formatted_date}).",
                "analysis_id": analysis.id
            })

        # Analyse synchrone pour un seul rapport (plus rapide et fiable)
        try:
            rapport_j = Rapport.query.get(rapport_id)
            student_j = User.query.get(rapport.auteur_id) if rapport else None
            if not rapport_j or not student_j:
                return jsonify({"error": "Rapport ou étudiant introuvable", "status": "error"}), 404

            analysis_j = PlagiatAnalysis.query.filter_by(rapport_id=rapport_id).first()

            if analysis_j:
                try:
                    PlagiatMatch.query.filter_by(analysis_id=analysis_j.id).delete()
                    db.session.flush()
                except Exception:
                    db.session.rollback()
            else:
                analysis_j = PlagiatAnalysis(rapport_id=rapport_id)
                db.session.add(analysis_j)

            db.session.flush()

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            result = loop.run_until_complete(analyze_single_rapport(rapport_j, student_j, analysis_obj=analysis_j))

            matches_count = len(result.get("sources", []))

            analysis_j.similarity_score = result["similarity"]
            analysis_j.originality_score = result["originality"]
            analysis_j.risk_level = result["risk"]
            analysis_j.total_matches = matches_count
            analysis_j.sources_count = matches_count
            analysis_j.status = "completed"
            analysis_j.analyzed_at = datetime.utcnow()
            analysis_j.ai_score = result.get("ai_score", 0)
            analysis_j.chunks_analyzed = result.get("chunks_analyzed", 0)
            analysis_j.chunks_with_matches = result.get("chunks_with_matches", 0)
            # Save detailed stats
            analysis_j.word_count = result.get("word_count", 0)
            analysis_j.unique_words = result.get("unique_words", 0)
            analysis_j.character_count = result.get("character_count", 0)
            analysis_j.paragraph_count = result.get("paragraph_count", 0)
            analysis_j.readability_score = result.get("readability_score", 0)

            saved_matches = PlagiatMatch.query.filter_by(analysis_id=analysis_j.id).count()

            db.session.commit()

            return jsonify({
                "analysis": result,
                "status": "completed",
                "matches_saved": saved_matches,
                "analysis_id": analysis_j.id
            }), 200

        except SQLAlchemyError as e:
            db.session.rollback()
            return jsonify({"error": "Erreur de base de données: " + str(e), "status": "error"}), 500
        except Exception as e:
            return jsonify({"error": str(e), "status": "error"}), 500

    except Exception as e:
        return jsonify({"error": str(e), "status": "error"}), 500


@plagiat_analysis_bp.route("/dashboard", methods=["GET"])
@jwt_required()
@admin_or_teacher_only
def dashboard_plagiat():
    """Endpoint : données complètes du tableau de bord plagiat."""
    results = (
        db.session.query(Rapport, User, Student, PlagiatAnalysis)
        .join(User, User.id == Rapport.auteur_id)
        .outerjoin(Student, Student.user_id == User.id)
        .outerjoin(PlagiatAnalysis, PlagiatAnalysis.rapport_id == Rapport.id)
        .all()
    )

    data = []
    try:
        for rapport, user, student_info, analysis in results:
            user_prenom = user.prenom if user else "N/A"
            user_name = user.name if user else "Inconnu"
            student_matricule = getattr(student_info, 'cne', 'N/A')
            student_specialty = getattr(student_info, 'filiere', '--')
            student_level = getattr(student_info, 'niveau', '--')

            analysis_id = None
            similarity_score = 0
            originality_score = 100
            risk_level = "none"
            total_matches = 0
            sources_count = 0
            status = "pending"
            analyzed_at = None

            if analysis:
                analysis_id = analysis.id
                similarity_score = analysis.similarity_score or 0
                originality_score = analysis.originality_score or 100
                risk_level = analysis.risk_level
                total_matches = analysis.total_matches
                sources_count = analysis.sources_count
                status = analysis.status
                analyzed_at = analysis.analyzed_at

            jury_names = []
            if rapport and rapport.soutenance:
                soutenances = rapport.soutenance if isinstance(rapport.soutenance, list) else [rapport.soutenance]
                for sout in soutenances:
                    if sout and hasattr(sout, 'juries'):
                        for j in sout.juries:
                            if j.teacher:
                                jury_names.append(f"{j.teacher.name} ({j.role})")

            data.append({
                "id": analysis_id,
                "rapportId": rapport.id,
                "studentId": user.id if user else None,
                "studentName": user_name,
                "studentPrenom": user_prenom,
                "studentMatricule": student_matricule,
                "specialty": student_specialty,
                "level": student_level,
                "rapportName": rapport.filename if rapport else "Non lié",
                "similarityScore": int(similarity_score),
                "originalityScore": int(originality_score),
                "riskLevel": risk_level,
                "totalMatches": total_matches,
                "sourcesCount": sources_count,
                "status": status,
                "analyzedAt": analyzed_at.isoformat() if analyzed_at else None,
                "juryAssigned": jury_names
            })

        return jsonify(data)
    except Exception as e:
        return jsonify({"message": "Server error fetching plagiarism data"}), 500


@plagiat_analysis_bp.route("/analysis/<int:analysis_id>", methods=["GET"])
@jwt_required()
@admin_or_teacher_only
def get_analysis_details(analysis_id):
    """Endpoint : détail d'une analyse (matches, scores, stats textuelles)."""
    try:
        analysis = (
            db.session.query(PlagiatAnalysis)
            .options(
                joinedload(PlagiatAnalysis.rapport).joinedload(Rapport.author).joinedload(User.student_profile),
                joinedload(PlagiatAnalysis.matches),
            )
            .filter(PlagiatAnalysis.id == analysis_id)
            .first()
        )

        if not analysis:
            return jsonify({"message": f"Analyse de plagiat (ID: {analysis_id}) non trouvée"}), 404

        rapport = analysis.rapport
        user = rapport.author if rapport else None
        student_info = user.student_profile if user else None

        match_details = [{
            "matchId": match.id,
            "text": match.text,
            "sourceUrl": match.source_url,
            "source": match.source,
            "score": match.score,
            "similarity": match.similarity,
            "matchedText": match.matched_text,
            "originalText": match.original_text,
            "page": match.page,
            "chunkIndex": match.chunk_index,
        } for match in analysis.matches]

        jury_names = []
        if rapport and rapport.soutenance:
            soutenances = rapport.soutenance if isinstance(rapport.soutenance, list) else [rapport.soutenance]
            for sout in soutenances:
                if sout and hasattr(sout, 'juries'):
                    for j in sout.juries:
                        if j.teacher:
                            jury_names.append(f"{j.teacher.name} ({j.role})")

        data = {
            "id": analysis.id,
            "similarityScore": analysis.similarity_score,
            "originalityScore": analysis.originality_score,
            "riskLevel": analysis.risk_level,
            "status": analysis.status,
            "analyzedAt": analysis.analyzed_at.isoformat() if analysis.analyzed_at else None,
            "warnings": getattr(analysis, 'warnings', None),
            "recommendations": getattr(analysis, 'recommendations', None),
            "aiScore": analysis.ai_score,
            "totalMatches": analysis.total_matches,
            "sourcesCount": analysis.sources_count,
            "chunksAnalyzed": analysis.chunks_analyzed,
            "chunksWithMatches": analysis.chunks_with_matches,
            "wordCount": analysis.word_count,
            "uniqueWords": analysis.unique_words,
            "readabilityScore": analysis.readability_score,
            "characterCount": analysis.character_count,
            "paragraphCount": analysis.paragraph_count,
            "rapportInfo": {
                "rapportId": rapport.id if rapport else None,
                "filename": rapport.filename if rapport else "N/A",
                "storagePath": rapport.storage_path if rapport else "N/A",
                "createdAt": rapport.created_at.isoformat() if rapport else None,
            },
            "studentInfo": {
                "userId": user.id if user else None,
                "prenom": user.prenom if user else "N/A",
                "name": user.name if user else "N/A",
                "email": user.email if user else "N/A",
                "matricule": getattr(student_info, 'cne', 'N/A'),
                "cin": getattr(student_info, 'cin', 'N/A'),
                "tel": getattr(student_info, 'tel', 'N/A'),
                "specialty": getattr(student_info, 'filiere', 'N/A'),
                "level": getattr(student_info, 'niveau', 'N/A'),
            },
            "juryAssigned": jury_names,
            "matches": match_details
        }

        return jsonify(data)
    except Exception as e:
        return jsonify({"message": f"Server error: {str(e)}"}), 500

@plagiat_analysis_bp.route("/generate-report/<int:analysis_id>", methods=["POST"])
@jwt_required()
@admin_or_teacher_only
def generate_plagiat_report(analysis_id):
    """Génère et télécharge le rapport PDF de l'analyse anti-plagiat."""
    from ...services.pdf_service import DocumentGenerator

    analysis = db.session.query(PlagiatAnalysis).filter_by(id=analysis_id).first()
    if not analysis:
        return jsonify({"message": "Analyse non trouvée"}), 404

    rapport = analysis.rapport
    user = rapport.author if rapport else None
    student_info = user.student_profile if user else None

    matches = [{
        "source": m.source,
        "similarity": m.similarity,
        "matched_text": m.matched_text or m.text,
    } for m in analysis.matches]

    pdf_buffer = DocumentGenerator.generate_plagiat_report({
        "etudiant": f"{user.prenom} {user.name}" if user else "N/A",
        "matricule": getattr(student_info, 'cne', 'N/A'),
        "filiere": getattr(student_info, 'filiere', 'N/A'),
        "rapport": rapport.filename if rapport else "N/A",
        "similarity": analysis.similarity_score or 0,
        "originality": analysis.originality_score or 100,
        "risk": analysis.risk_level or "low",
        "ai_score": analysis.ai_score or 0,
        "chunks_analyzed": analysis.chunks_analyzed or 0,
        "chunks_with_matches": analysis.chunks_with_matches or 0,
        "matches": matches,
    })

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"rapport-plagiat-{analysis_id}.pdf",
        mimetype="application/pdf"
    )

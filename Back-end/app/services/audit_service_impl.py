
import os
import json
from app.utils.guide_config import ENSIASD_RULES, PROMPT_AUDIT
from app.ai import llm_client


def clean_json_text(text):
    """Nettoie la réponse JSON de Gemini (retire les balises markdown éventuelles)."""
    text = text.replace("```json", "").replace("```", "").strip()
    start = text.find('{')
    end = text.rfind('}') + 1
    if start != -1 and end != -1:
        return text[start:end]
    return text


def analyze_pdf(pdf_path):
    """
    Uploads PDF to Gemini and requests analysis based on ENSIASD rules.
    Returns a dictionary (parsed JSON).
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found at {pdf_path}")

    # Validate file extension
    file_extension = os.path.splitext(pdf_path)[1].lower()
    if file_extension != '.pdf':
        print(f"[!] Fichier non-PDF détecté: {pdf_path} (extension: {file_extension})")
        return {
            "summary": f"⚠️ Le fichier soumis n'est pas un PDF (format détecté: {file_extension}). Veuillez soumettre un document PDF.",
            "layout_validation": {
                "score": "0/5",
                "issues": [
                    f"Format de fichier invalide: {file_extension}",
                    "Seuls les fichiers PDF sont acceptés pour l'audit automatique.",
                    "Veuillez convertir votre document en PDF avant de le soumettre."
                ]
            },
            "content_validation": {
                "score": "0/5",
                "strengths": [],
                "weaknesses": [
                    "Format de fichier non supporté",
                    "Le document doit être au format PDF pour être analysé"
                ],
                "general_comment": "Merci de soumettre un fichier PDF pour permettre l'analyse automatique."
            }
        }

    if not llm_client.llm_available():
        return {
            "summary": "Service d'IA indisponible : clé API Gemini non configurée. L'audit automatique nécessite une connexion au service Gemini.",
            "layout_validation": {"score": "?", "issues": ["GEMINI_API_KEY manquante dans .env"]},
            "content_validation": {"score": "?", "strengths": [], "weaknesses": ["Service IA non configuré"], "general_comment": "Veuillez contacter l'administrateur."}
        }

    try:
        print(f"[>] Upload de {pdf_path} vers Gemini...")
        gemini_file = llm_client.upload_file(pdf_path, mime_type="application/pdf")
        if gemini_file is None:
            raise RuntimeError("Échec de l'upload du fichier vers Gemini")
        print("[OK] Fichier traité par Gemini.")

        formatted_prompt = PROMPT_AUDIT.format(rules=ENSIASD_RULES)
        print("[*] Audit complet (Forme + Fond) en cours...")

        raw_text = llm_client.generate_with_file(
            prompt=formatted_prompt,
            file_obj=gemini_file,
            temperature=0.2,
            max_output_tokens=8192,
            json_mode=True,
            timeout_retries=4,
        )

        if not raw_text:
            return {
                "summary": "L'analyse a été interrompue : le service Gemini est temporairement indisponible (forte demande). Réessayez dans quelques instants.",
                "layout_validation": {"score": "?", "issues": ["Service IA temporairement saturé"]},
                "content_validation": {"score": "?", "strengths": [], "weaknesses": ["Analyse non effectuée"], "general_comment": "Veuillez réessayer plus tard."}
            }

        cleaned_text = clean_json_text(raw_text)

        try:
            analysis_json = json.loads(cleaned_text)
            return analysis_json
        except json.JSONDecodeError as e:
            print(f"JSON Decode Error: {e}")
            print(f"Raw text: {cleaned_text[:500]}")
            return {
                "summary": "Erreur de formatage de la réponse IA.",
                "layout_validation": {"score": "?", "issues": ["L'IA n'a pas renvoyé de JSON valide."]},
                "content_validation": {"score": "?", "strengths": [], "weaknesses": ["Erreur technique IA"], "general_comment": ""}
            }

    except Exception as e:
        print(f"Error in analyze_pdf: {e}")
        # Graceful fallback for any other error
        return {
             "summary": "Erreur technique lors de l'analyse.",
             "layout_validation": {"score": "?", "issues": [str(e)]},
             "content_validation": {"score": "?", "strengths": [], "weaknesses": ["Erreur serveur"], "general_comment": "Veuillez réessayer plus tard."}
        }

"""
Client LLM partagé pour la plateforme ENSIASD.

Utilise le SDK officiel `google-genai` (Gemini Developer API).
- Fallback automatique entre plusieurs modèles si l'un est en surcharge (503)
  ou indisponible (429 quota / 404 modèle retiré).
- Garde-fou qualité : une réponse vide, un refus du modèle ou un texte
  dégénéré (répétition) est rejetée et le modèle suivant est essayé.
- Retourne None si aucun modèle ne répond : l'appelant doit alors
  utiliser son mode heuristique local (jamais de crash).
"""

import os
import time
import logging

from dotenv import load_dotenv

# Charge .env depuis la racine Back-end quel que soit le répertoire de lancement
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(_BACKEND_ROOT, ".env"))

logger = logging.getLogger(__name__)

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover
    genai = None
    types = None

# Ordre de préférence : gemini-3.5-flash-lite en premier (seul modèle avec
# du quota disponible sur le free tier au moment du test), puis les flash
# récents (meilleure qualité quand leur quota journalier est réinitialisé),
# gemini-3.1-flash-lite en dernier recours.
MODEL_FALLBACK_CHAIN = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.1-flash-lite",
]

_client = None

# Garde-fou qualité : refus typiques du modèle ou hors-sujet manifeste
_REFUSAL_PATTERNS = (
    "i cannot", "i can't", "as an ai", "language model",
    "i'm sorry", "i do not have", "i don't have access",
    "je ne peux pas répondre", "je suis désolé", "je n'ai pas accès",
    "en tant que modèle",
)


def _response_is_valid(text: str, json_mode: bool = False) -> bool:
    """
    Valide qu'une réponse LLM est exploitable :
    - non vide et assez longue
    - pas un refus du modèle
    - pas un texte dégénéré (même mot répété en boucle)
    - en json_mode : doit ressembler à du JSON
    """
    t = (text or "").strip()
    low = t.lower()
    if any(p in low for p in _REFUSAL_PATTERNS):
        logger.warning("Réponse rejetée : refus du modèle")
        return False
    if json_mode:
        if not t.startswith(("{", "[")) or len(t) < 10:
            logger.warning("Réponse rejetée : pas du JSON valide")
            return False
    elif len(t) < 20:
        return False
    words = t.split()
    if len(words) >= 10:
        unique_ratio = len({w.lower().strip(".,;:!?") for w in words}) / len(words)
        if unique_ratio < 0.25:
            logger.warning("Réponse rejetée : texte dégénéré/répétitif")
            return False
    return True


def _get_client():
    """Client Gemini initialisé une seule fois (API key depuis .env)."""
    global _client
    if _client is not None:
        return _client
    if genai is None:
        return None
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        logger.warning("GEMINI_API_KEY absente : mode heuristique local uniquement.")
        return None
    try:
        _client = genai.Client(api_key=api_key)
    except Exception as e:  # pragma: no cover
        logger.error("Impossible d'initialiser le client Gemini : %s", e)
        _client = None
    return _client


def llm_available() -> bool:
    """True si le client Gemini est configuré (clé API présente)."""
    return _get_client() is not None


def generate_text_with_source(
    prompt: str,
    system_instruction: str = None,
    temperature: float = 0.3,
    max_output_tokens: int = 4096,
    json_mode: bool = False,
    timeout_retries: int = 2,
    preferred_model: str = None,
) -> tuple[str | None, str | None]:
    """
    Génère via Gemini avec garde-fou qualité.
    Retourne (texte, nom_du_modèle) ou (None, None) si tout échoue.
    preferred_model : modèle choisi par l'utilisateur, essayé en premier.
    """
    client = _get_client()
    if client is None:
        return None, None
    text, model_used = _generate_via_gemini(
        client, prompt, system_instruction, temperature,
        max_output_tokens, json_mode, timeout_retries, preferred_model,
    )
    if text:
        return text, model_used or "gemini"
    return None, None


def _generate_via_gemini(
    client, prompt, system_instruction, temperature,
    max_output_tokens, json_mode, timeout_retries,
    preferred_model: str = None,
) -> tuple[str | None, str | None]:
    config_kwargs = {
        "temperature": temperature,
        "max_output_tokens": max_output_tokens,
    }
    if types is not None:
        # Timeout HTTP : évite qu'un appel Gemini hung bloque la requête
        # (et le verrou SQLite de la session) indéfiniment.
        config_kwargs["http_options"] = types.HttpOptions(timeout=60000)
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction
    if json_mode and types is not None:
        config_kwargs["response_mime_type"] = "application/json"
    config = types.GenerateContentConfig(**config_kwargs) if types else None

    # Le modèle choisi par l'utilisateur passe en premier, puis les autres
    chain = list(MODEL_FALLBACK_CHAIN)
    if preferred_model and preferred_model in chain:
        chain.remove(preferred_model)
        chain.insert(0, preferred_model)

    last_error = None
    for model in chain:
        for attempt in range(timeout_retries + 1):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=config,
                )
                text = (response.text or "").strip()
                if text and _response_is_valid(text, json_mode):
                    logger.info("Gemini OK via %s", model)
                    return text, model
                last_error = ValueError("Réponse vide ou invalide")
                break
            except Exception as e:
                last_error = e
                if _is_retryable(e) and attempt < timeout_retries:
                    time.sleep(3 * (attempt + 1))
                    continue
                logger.warning("Gemini %s échoué : %s", model, str(e)[:160])
                break  # modèle suivant

    logger.error("Tous les modèles Gemini ont échoué. Dernière erreur : %s", last_error)
    return None, None


def generate_text(
    prompt: str,
    system_instruction: str = None,
    temperature: float = 0.3,
    max_output_tokens: int = 4096,
    json_mode: bool = False,
    timeout_retries: int = 2,
    preferred_model: str = None,
) -> str | None:
    """
    Génère du texte via Gemini (garde-fou qualité inclus).
    Retourne le texte ou None.
    """
    text, _ = generate_text_with_source(
        prompt=prompt,
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        json_mode=json_mode,
        timeout_retries=timeout_retries,
        preferred_model=preferred_model,
    )
    return text


def _is_retryable(exc: Exception) -> bool:
    """503 surcharge / erreurs réseau temporaires -> réessayer.
    429 (quota journalier épuisé) n'est PAS réessayé : le quota ne se
    réinitialise pas en quelques secondes, on passe au modèle suivant."""
    msg = str(exc)
    return any(code in msg for code in ("503", "UNAVAILABLE", "Deadline"))


def upload_file(path: str, mime_type: str = "application/pdf", timeout: int = 120):
    """
    Upload un fichier vers l'API Files de Gemini et attend qu'il soit ACTIVE.
    Retourne l'objet File ou None.
    """
    client = _get_client()
    if client is None:
        return None
    try:
        f = client.files.upload(file=path, config={"mime_type": mime_type})
    except Exception as e:
        logger.error("Upload Gemini impossible : %s", e)
        return None

    start = time.time()
    while getattr(f, "state", None) and "PROCESSING" in str(f.state):
        if time.time() - start > timeout:
            logger.error("Upload Gemini : traitement trop long")
            return None
        time.sleep(2)
        try:
            f = client.files.get(name=f.name)
        except Exception:
            break
    if getattr(f, "state", None) and "FAILED" in str(f.state):
        logger.error("Upload Gemini : le fichier a échoué côté Google")
        return None
    return f


def generate_with_file(
    prompt: str,
    file_obj,
    system_instruction: str = None,
    temperature: float = 0.2,
    max_output_tokens: int = 8192,
    json_mode: bool = True,
    timeout_retries: int = 2,
) -> str | None:
    """generate_content avec un fichier uploadé (PDF) en contexte."""
    client = _get_client()
    if client is None or file_obj is None:
        return None

    config_kwargs = {
        "temperature": temperature,
        "max_output_tokens": max_output_tokens,
        "safety_settings": [
            types.SafetySetting(category=c, threshold="BLOCK_NONE")
            for c in (
                "HARM_CATEGORY_HARASSMENT",
                "HARM_CATEGORY_HATE_SPEECH",
                "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "HARM_CATEGORY_DANGEROUS_CONTENT",
            )
        ],
    }
    if types is not None:
        config_kwargs["http_options"] = types.HttpOptions(timeout=90000)
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction
    if json_mode and types is not None:
        config_kwargs["response_mime_type"] = "application/json"
    config = types.GenerateContentConfig(**config_kwargs) if types else None

    last_error = None
    for model in MODEL_FALLBACK_CHAIN:
        for attempt in range(timeout_retries + 1):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=[file_obj, prompt],
                    config=config,
                )
                text = (response.text or "").strip()
                if text and _response_is_valid(text, json_mode):
                    logger.info("Gemini fichier OK via %s", model)
                    return text
                last_error = ValueError("Réponse vide ou invalide")
                break
            except Exception as e:
                last_error = e
                if _is_retryable(e) and attempt < timeout_retries:
                    time.sleep(5 * (attempt + 1))
                    continue
                logger.warning("Gemini fichier %s échoué : %s", model, str(e)[:160])
                break

    logger.error("Audit fichier : tous les modèles ont échoué : %s", last_error)
    return None

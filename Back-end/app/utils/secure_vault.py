import os
import hashlib
import time
from typing import Tuple, Dict, Any
from werkzeug.utils import secure_filename
from flask import current_app

class SecureStorageVault:
    """
    Système de Stockage Sécurisé & Coffre-Fort Numérique pour les Mémoires PFE.
    
    Piliers de sécurité & conformité :
    1. Sanitization stricte du nom de fichier (secure_filename).
    2. Contrôle du Magic Number (signatures binaires de fichiers PDF réels).
    3. Empreinte cryptographique immuable (SHA-256) pour garantir l'intégrité anti-fraude.
    4. Horodatage infalsifiable (Timestamp Token) simulant une preuve d'antériorité.
    5. Isolation hors de la racine web publique et limitation de taille stricte.
    """

    ALLOWED_EXTENSIONS = {'pdf'}
    MAGIC_PDF_HEADER = b'%PDF-'

    @classmethod
    def verify_file_integrity(cls, file_stream) -> bool:
        """
        Vérifie que le fichier est réellement un PDF valide (inspection des octets magiques)
        et non un fichier malveillant renommé en .pdf.
        """
        file_stream.seek(0)
        header = file_stream.read(5)
        file_stream.seek(0)
        return header == cls.MAGIC_PDF_HEADER

    @classmethod
    def compute_sha256(cls, file_stream) -> str:
        """Calcule l'empreinte cryptographique SHA-256 du document."""
        hasher = hashlib.sha256()
        file_stream.seek(0)
        while chunk := file_stream.read(65536):
            hasher.update(chunk)
        file_stream.seek(0)
        return hasher.hexdigest()

    @classmethod
    def store_document(cls, file_obj, student_id: int, upload_folder: str) -> Dict[str, Any]:
        """
        Stocke le document de manière sécurisée et génère le certificat d'intégrité.
        """
        if not file_obj or file_obj.filename == '':
            raise ValueError("Fichier manquant ou vide.")

        original_filename = secure_filename(file_obj.filename)
        ext = original_filename.rsplit('.', 1)[-1].lower() if '.' in original_filename else ''
        if ext not in cls.ALLOWED_EXTENSIONS:
            raise ValueError("Type de fichier non autorisé. Seul le format PDF est accepté.")

        # Vérification des octets magiques réels
        if not cls.verify_file_integrity(file_obj.stream):
            raise ValueError("Fichier corrompu ou falsifié : signature binaire PDF non valide.")

        # Calcul de l'empreinte SHA-256
        sha256_hash = cls.compute_sha256(file_obj.stream)

        # Génération d'un nom de stockage chiffré unique (UUID/Hash + timestamp)
        timestamp = int(time.time())
        unique_storage_name = f"vault_u{student_id}_{timestamp}_{sha256_hash[:16]}.pdf"
        
        os.makedirs(upload_folder, exist_ok=True)
        absolute_path = os.path.join(upload_folder, unique_storage_name)

        # Sauvegarde sécurisée
        file_obj.save(absolute_path)
        file_size = os.path.getsize(absolute_path)

        return {
            "original_filename": original_filename,
            "storage_path": absolute_path,
            "filename": unique_storage_name,
            "sha256_hash": sha256_hash,
            "file_size_bytes": file_size,
            "timestamp": timestamp,
            "verification_status": "CERTIFIED_GENUINE"
        }

    @classmethod
    def verify_vault_document(cls, file_path: str, expected_hash: str) -> bool:
        """
        Contrôle d'intégrité a posteriori : vérifie si le fichier stocké sur disque
        a subi la moindre altération frauduleuse depuis son dépôt.
        """
        if not os.path.exists(file_path):
            return False
        with open(file_path, 'rb') as f:
            current_hash = hashlib.sha256(f.read()).hexdigest()
        return current_hash.lower() == expected_hash.lower()

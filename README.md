# Plateforme de Gestion Intelligente des Soutenances

Application web complète pour la gestion des soutenances académiques (PFE et stages) avec planification automatique, IA intégrée et délibération.

## 🏗️ Architecture

- **Frontend** : React/TypeScript + Vite + Material-UI (port 3039)
- **Backend** : Flask + SQLAlchemy + JWT (port 5000)
- **Base de données** : SQLite avec 13 tables + 7 index
- **IA** : Google Gemini avec garde-fou qualité et repli local
- **Planification** : OR-Tools (SmartScheduler)
- **Email** : SMTP pour les rappels automatiques

## 📋 Prérequis

- Python 3.10+
- Node.js 18+
- npm ou yarn

## 🚀 Installation

### Backend

```bash
cd Back-end
pip install -r requirements.txt
cp .env.example .env
# Éditez .env avec vos clés (GEMINI_API_KEY, MAIL_USERNAME, MAIL_PASSWORD, ADMIN_PASSWORD)
python run.py
```

Le backend démarre sur `http://127.0.0.1:5000`

### Frontend

```bash
cd Front-end
npm install
npm run dev
```

Le frontend démarre sur `http://localhost:3039`

## 🔑 Comptes par défaut

- **Admin** : `admin@ensiasd.ac.ma` / `admin123`
- **Jury** : `prof.elkholy@ensiasd.ac.ma` / `Teacher@123`
- **Étudiant** : `salma.bennani@edu.uiz.ac.ma` / `Student@123`

## ✨ Fonctionnalités

### Espace Administrateur
- Gestion des utilisateurs (admin, jury, étudiant)
- Gestion des salles et indisponibilités
- Planification automatique des soutenances (SmartScheduler)
- Appariement intelligent des jurys selon le sujet
- Page Étudiants avec filtres et exports
- Page Délibération : mentions, classement, taux de réussite
- Exports Excel et calendrier ICS
- Création de campagnes de dépôt
- Gestion des annonces ciblées

### Espace Jury
- Tableau de bord avec statistiques
- Évaluation sur 4 critères (20 points)
- Jury CoPilot IA : résumé rapport + questions jury
- Génération PV PDF officiel
- Consultation des rapports assignés
- Déclaration d'indisponibilités
- Module de détection de plagiat

### Espace Étudiant
- Dossier de soutenance numérique (multi-pièces)
- Dépôt groupé en ZIP
- Suivi des statuts de validation
- Assistant IA conversationnel
- Coach oral : analyse du discours
- Historique des fichiers
- Notifications ciblées

## 🗂️ Structure du projet

```
├── Back-end/
│   ├── app/
│   │   ├── api/          # Routes Flask (95 endpoints)
│   │   ├── ai/           # Services IA (Gemini, copilot, coach)
│   │   ├── models.py     # SQLAlchemy models (13 tables)
│   │   ├── services/     # Services métier
│   │   └── uploads/      # Fichiers uploadés
│   ├── requirements.txt
│   ├── run.py
│   └── .env.example
└── Front-end/
    ├── src/
    │   ├── api/          # API client
    │   ├── pages/        # Pages admin, jury, étudiant
    │   ├── components/   # Composants réutilisables
    │   └── layouts/      # Layouts et navigation
    ├── package.json
    └── vite.config.ts
```

## 🔐 Sécurité

- Authentification JWT avec tokens access/refresh
- RBAC (3 rôles : admin, jury, student)
- Rate limiting (5 req/min pour login)
- Validation des uploads (MIME type, taille, chemin)
- Hashage des mots de passe (werkzeug)
- Empreinte SHA-256 pour vérification d'intégrité
- Garde-fou IA (filtre anti-refus, longueur min, repli local)

## 🤖 Services IA

- **Jury CoPilot** : Résumé automatique du rapport + questions recommandées
- **Assistant conversationnel** : Réponses contextuelles pour les étudiants
- **Coach oral** : Analyse du rythme, structure, conseils, flashcards
- **Détection de plagiat** : Similarité + score IA via Gemini
- **Audit rapport** : Vérification forme et fond

## 📊 Délibération

Calcul automatique des résultats :
- **Très Bien** : 16/20 et plus
- **Bien** : 14/20 et plus
- **Assez Bien** : 12/20 et plus
- **Passable** : 10/20 et plus
- **Ajourné** : moins de 10

Export : Excel (.xlsx) + Calendrier (.ics)

## 📧 Rappels automatiques

Le système envoie des emails aux étudiants sans rapport :
- **J-3** : Rappel standard
- **J-1** : "URGENT"
- **J** : "DERNIÈRE CHANCE"

## 🗄️ Base de données

13 tables SQLite :
- users, soutenances, juries, evaluations
- campaigns, student_defense_files, document_submissions
- announcements, unavailabilities, conversations
- plagiat_analyses, deliberation_records, salles

7 index optimisés sur les colonnes fréquemment queryées.

## 📝 Configuration

Variables d'environnement (`.env`) :
```
ADMIN_EMAIL=admin@ensiasd.ac.ma
ADMIN_PASSWORD=admin123
GEMINI_API_KEY=votre_clé_gemini  # OBLIGATOIRE pour les fonctionnalités IA
MAIL_USERNAME=votre_email_smtp   # Optionnel pour les rappels email
MAIL_PASSWORD=votre_password_smtp
JWT_SECRET_KEY=votre_clé_secrète
```

### ⚠️ Important : Clé API Gemini

Les fonctionnalités IA (Assistant, Jury CoPilot, Coach oral, Plagiat) nécessitent une clé API Google Gemini.

**Pour obtenir une clé gratuite :**
1. Allez sur https://makersuite.google.com/app/apikey
2. Connectez-vous avec votre compte Google
3. Cliquez "Create API key"
4. Copiez la clé et ajoutez-la dans `Back-end/.env` :
   ```
   GEMINI_API_KEY=AIzaSy...votre_clé_ici
   ```

**Sans clé Gemini**, l'IA ne fonctionnera pas mais le reste de l'application (planification, gestion, évaluation, délibération) restera opérationnel.

## 🧪 Tests

L'application a été testée avec :
- Backend : compilation Python (0 erreur)
- Frontend : TypeScript `tsc --noEmit` (0 erreur)
- Endpoints : 95 routes vérifiées
- Authentification : admin, jury, étudiant (tous fonctionnels)

## 📄 License

Projet académique - ENSIASD

## 👥 Auteurs

- Équipe G6
- Plateforme de gestion intelligente des soutenances académiques

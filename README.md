# 🤖 JobAI Pro — Guide de déploiement complet

## Architecture
- **Flask** — serveur web Python
- **SQLite** — base de données (un fichier, zéro config)
- **Anthropic Claude** — génération IA des lettres et posts
- **Playwright** — automatisation navigateur LinkedIn
- **Multi-utilisateurs** — isolation complète par compte

---

## 🖥️ Installation locale (test sur votre PC)

```bash
# 1. Installer les dépendances
pip install -r requirements.txt

# 2. Installer le navigateur Playwright
playwright install chromium

# 3. Lancer l'application
python app.py

# 4. Ouvrir dans le navigateur
# http://localhost:5000
```

---

## 🌐 Déploiement en ligne — Railway.app (GRATUIT)

### Étape 1 — Créer un compte GitHub
Allez sur github.com et créez un compte gratuit.

### Étape 2 — Créer un dépôt GitHub
```bash
git init
git add .
git commit -m "JobAI Pro initial"
git branch -M main
git remote add origin https://github.com/VOTRE_NOM/jobai-pro.git
git push -u origin main
```

### Étape 3 — Déployer sur Railway
1. Allez sur **railway.app** → créez un compte gratuit
2. Cliquez **"New Project"** → **"Deploy from GitHub repo"**
3. Sélectionnez votre dépôt `jobai-pro`
4. Railway détecte `requirements.txt` et déploie automatiquement
5. Votre URL sera : `https://jobai-pro-xxx.up.railway.app`

### Étape 4 — Variables d'environnement Railway
Dans Railway → Settings → Variables, ajoutez :
```
SECRET_KEY = votre_cle_secrete_aleatoire_longue
PORT = 5000
```

---

## 🌐 Alternative — Render.com (GRATUIT)

1. render.com → **New Web Service**
2. Connect GitHub → sélectionnez `jobai-pro`
3. **Build Command** : `pip install -r requirements.txt && playwright install chromium`
4. **Start Command** : `python app.py`
5. URL : `https://jobai-pro.onrender.com`

---

## 👤 Ce que fait l'utilisateur

1. **Inscription** — crée un compte gratuit sur votre URL
2. **Profil** — entre ses infos : nom, ville, secteur, clé API Anthropic, CV PDF
3. **Dashboard** — lance les agents en un clic
4. **Email** — reçoit les offres et répond OUI/NON
5. **Suivi** — voit toutes ses candidatures en temps réel

---

## 🔒 Sécurité

- Mots de passe hashés SHA256
- Données isolées par utilisateur (SQLite)
- Clés API jamais partagées entre comptes
- Sessions Flask sécurisées

---

## 📁 Structure des fichiers

```
jobai_saas/
├── app.py              # Serveur Flask principal
├── models.py           # Base de données SQLite
├── agents_runner.py    # Moteur d'exécution des agents
├── requirements.txt    # Dépendances Python
├── Procfile            # Config Railway
├── railway.json        # Config déploiement
├── templates/
│   ├── base.html       # Template de base
│   ├── landing.html    # Page d'accueil
│   ├── login.html      # Connexion
│   ├── register.html   # Inscription
│   ├── dashboard.html  # Tableau de bord
│   ├── profil.html     # Configuration profil
│   ├── candidatures.html # Suivi candidatures
│   └── logs.html       # Logs agents
├── uploads/            # CVs uploadés (auto-créé)
└── user_data/          # Données par utilisateur (auto-créé)
```

---

## ⚠️ Vos agents existants

**Vos agents dans C:\ai_linkedin_bot\ ne sont PAS affectés.**
Cette application est entièrement séparée et indépendante.

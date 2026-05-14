"""
JobAI Pro — Application principale Flask
Serveur web multi-utilisateurs avec authentification
"""

from flask import (Flask, render_template, request, redirect, url_for,
                   session, jsonify, flash, send_from_directory)
from werkzeug.utils import secure_filename
from functools import wraps
import os, json
from pathlib import Path
from datetime import datetime

from models import (init_db, creer_utilisateur, authentifier, get_user,
                    get_profil, sauvegarder_profil, sauvegarder_cv_filename,
                    get_candidatures, get_stats, get_logs, ajouter_log,
                    get_agent_statuts)
from agents_runner import (lancer_agent, agent_en_cours, get_tous_statuts,
                            AGENTS)

# ============================================================
# CONFIG
# ============================================================

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "jobai_secret_2024_xK9mP")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10MB max upload
UPLOAD_FOLDER = "uploads"
Path(UPLOAD_FOLDER).mkdir(exist_ok=True)

LANGUES = {
    "fr": {
        "titre":          "JobAI Pro — Recherche d'emploi automatisée",
        "connexion":      "Connexion",
        "inscription":    "Créer un compte",
        "dashboard":      "Tableau de bord",
        "profil":         "Mon profil",
        "candidatures":   "Mes candidatures",
        "logs":           "Logs",
        "deconnexion":    "Déconnexion",
        "lancer":         "Lancer",
        "arreter":        "Arrêter",
        "en_cours":       "En cours...",
        "en_attente":     "En attente",
        "termine":        "Terminé",
        "erreur":         "Erreur",
        "sauvegarder":    "Sauvegarder",
        "offres":         "Offres trouvées",
        "candidat":       "Candidatures",
        "easy":           "Easy Apply",
        "entretiens":     "Entretiens",
        "actifs":         "Agents actifs",
        "bienvenue":      "Bonjour",
        "slogan":         "Votre IA de recherche d'emploi — automatisée, efficace, personnalisée",
    },
    "en": {
        "titre":          "JobAI Pro — Automated Job Search",
        "connexion":      "Login",
        "inscription":    "Create account",
        "dashboard":      "Dashboard",
        "profil":         "My profile",
        "candidatures":   "My applications",
        "logs":           "Logs",
        "deconnexion":    "Logout",
        "lancer":         "Launch",
        "arreter":        "Stop",
        "en_cours":       "Running...",
        "en_attente":     "Idle",
        "termine":        "Done",
        "erreur":         "Error",
        "sauvegarder":    "Save",
        "offres":         "Jobs found",
        "candidat":       "Applications",
        "easy":           "Easy Apply",
        "entretiens":     "Interviews",
        "actifs":         "Active agents",
        "bienvenue":      "Hello",
        "slogan":         "Your AI job search engine — automated, efficient, personalized",
    }
}

# ============================================================
# DÉCORATEUR AUTH
# ============================================================

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def get_lang():
    return session.get("langue", "fr")

def t(key):
    return LANGUES.get(get_lang(), LANGUES["fr"]).get(key, key)

# ============================================================
# PAGE ACCUEIL / LANDING
# ============================================================

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    lang = request.args.get("lang", "fr")
    return render_template("landing.html", t=LANGUES[lang], lang=lang)

# ============================================================
# AUTHENTIFICATION
# ============================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    lang = request.args.get("lang", session.get("langue", "fr"))
    if request.method == "POST":
        email    = request.form.get("email", "")
        password = request.form.get("password", "")
        lang     = request.form.get("lang", "fr")
        result   = authentifier(email, password)
        if result["ok"]:
            session["user_id"] = result["user"]["id"]
            session["langue"]  = result["user"]["langue"]
            return redirect(url_for("dashboard"))
        flash(result["error"], "error")
    return render_template("login.html", t=LANGUES[lang], lang=lang)

@app.route("/register", methods=["GET", "POST"])
def register():
    lang = request.args.get("lang", "fr")
    if request.method == "POST":
        email    = request.form.get("email", "")
        password = request.form.get("password", "")
        nom      = request.form.get("nom_complet", "")
        lang     = request.form.get("lang", "fr")
        result   = creer_utilisateur(email, password, nom, lang)
        if result["ok"]:
            session["user_id"] = result["user_id"]
            session["langue"]  = lang
            flash("Compte créé avec succès ! Configurez votre profil.", "success")
            return redirect(url_for("profil"))
        flash(result["error"], "error")
    return render_template("register.html", t=LANGUES[lang], lang=lang)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/set-lang/<lang>")
def set_lang(lang):
    if lang in ["fr", "en"]:
        session["langue"] = lang
    return redirect(request.referrer or url_for("dashboard"))

# ============================================================
# DASHBOARD
# ============================================================

@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    user    = get_user(user_id)
    profil  = get_profil(user_id)
    stats   = get_stats(user_id)
    lang    = get_lang()
    return render_template("dashboard.html",
                           user=user, profil=profil, stats=stats,
                           agents=AGENTS, t=LANGUES[lang], lang=lang)

# ============================================================
# PROFIL
# ============================================================

@app.route("/profil", methods=["GET", "POST"])
@login_required
def profil():
    user_id = session["user_id"]
    user    = get_user(user_id)
    lang    = get_lang()
    saved   = False

    if request.method == "POST":
        data = dict(request.form)

        # Upload CV
        if "cv_file" in request.files:
            cv = request.files["cv_file"]
            if cv and cv.filename.endswith(".pdf"):
                filename = f"cv_{user_id}_{secure_filename(cv.filename)}"
                cv_path  = Path(f"user_data/{user_id}/cv/{filename}")
                cv.save(cv_path)
                sauvegarder_cv_filename(user_id, str(cv_path))
                ajouter_log(user_id, "system", f"📄 CV uploadé : {filename}")

        sauvegarder_profil(user_id, data)
        saved = True
        flash("Profil sauvegardé ✅" if lang == "fr" else "Profile saved ✅", "success")

    p = get_profil(user_id)
    return render_template("profil.html",
                           user=user, profil=p, saved=saved,
                           t=LANGUES[lang], lang=lang)

# ============================================================
# CANDIDATURES
# ============================================================

@app.route("/candidatures")
@login_required
def candidatures():
    user_id = session["user_id"]
    user    = get_user(user_id)
    rows    = get_candidatures(user_id, limit=100)
    stats   = get_stats(user_id)
    lang    = get_lang()
    return render_template("candidatures.html",
                           user=user, rows=rows, stats=stats,
                           t=LANGUES[lang], lang=lang)

# ============================================================
# LOGS
# ============================================================

@app.route("/logs")
@login_required
def logs():
    user_id = session["user_id"]
    user    = get_user(user_id)
    agent   = request.args.get("agent")
    rows    = get_logs(user_id, agent=agent, limit=200)
    lang    = get_lang()
    return render_template("logs.html",
                           user=user, rows=rows, agents=AGENTS,
                           agent_filtre=agent, t=LANGUES[lang], lang=lang)

# ============================================================
# API — AGENTS
# ============================================================

@app.route("/api/lancer/<agent>", methods=["POST"])
@login_required
def api_lancer(agent):
    user_id = session["user_id"]
    profil  = get_profil(user_id)
    if not profil.get("openai_key"):
        return jsonify({"ok": False, "msg": "Clé API non configurée — allez dans Mon profil"})
    result = lancer_agent(user_id, agent)
    return jsonify(result)

@app.route("/api/statuts")
@login_required
def api_statuts():
    user_id = session["user_id"]
    statuts = get_tous_statuts(user_id)
    stats   = get_stats(user_id)

    # Dernières offres trouvées
    offres_path = Path(f"user_data/{user_id}/offres_temp.json")
    nb_offres = 0
    if offres_path.exists():
        try:
            nb_offres = len(json.loads(offres_path.read_text()))
        except Exception:
            pass

    return jsonify({
        "agents": statuts,
        "stats":  stats,
        "offres": nb_offres
    })

@app.route("/api/logs/<agent>")
@login_required
def api_logs_agent(agent):
    user_id = session["user_id"]
    rows    = get_logs(user_id, agent=agent, limit=50)
    content = "\n".join(f"[{r['created_at'][11:19]}] {r['message']}" for r in reversed(rows))
    return jsonify({"content": content or "Aucun log disponible."})

@app.route("/api/candidatures-recentes")
@login_required
def api_candidatures_recentes():
    user_id = session["user_id"]
    rows    = get_candidatures(user_id, limit=10)
    return jsonify({"rows": rows})

# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    init_db()
    print("=" * 55)
    print("  🤖 JobAI Pro — Démarrage")
    print("  http://localhost:5000")
    print("=" * 55)
    app.run(host="0.0.0.0", port=5000, debug=False)

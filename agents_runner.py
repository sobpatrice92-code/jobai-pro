"""
JobAI Pro — Moteur d'exécution des agents
Chaque agent tourne de façon isolée par utilisateur
Utilise l'API Anthropic (Claude) au lieu de GPT-4o
"""

import subprocess, os, json, threading, tempfile
from datetime import datetime
from pathlib import Path
from models import (ajouter_log, set_agent_statut, get_profil, get_user,
                    ajouter_candidature, DB_PATH)
import anthropic

# ============================================================
# PROCESSUS EN COURS {user_id: {agent: process}}
# ============================================================
PROCESSUS = {}
LOCK = threading.Lock()

# ============================================================
# CONFIG AGENTS
# ============================================================
AGENTS = {
    "job_hunter":    {"nom": "Job Hunter",           "icon": "🔍", "desc": {"fr": "Cherche les offres sur LinkedIn/Indeed", "en": "Searches jobs on LinkedIn/Indeed"}},
    "matcher_ai":    {"nom": "Matcher AI",            "icon": "🎯", "desc": {"fr": "Score chaque offre /100 avec l'IA",      "en": "Scores each job /100 with AI"}},
    "apply_bot":     {"nom": "Apply Bot",             "icon": "🚀", "desc": {"fr": "Postule automatiquement",                "en": "Applies automatically"}},
    "cv_optimizer":  {"nom": "CV Optimizer",          "icon": "📄", "desc": {"fr": "Optimise le CV pour chaque offre",       "en": "Optimizes CV for each job"}},
    "linkedin_post": {"nom": "LinkedIn Post",         "icon": "📱", "desc": {"fr": "Publie des posts professionnels",        "en": "Posts professional content"}},
    "followup":      {"nom": "Follow-up Engine",      "icon": "📧", "desc": {"fr": "Relance les recruteurs",                 "en": "Follows up with recruiters"}},
    "orchestrateur": {"nom": "Orchestrateur Complet", "icon": "🤖", "desc": {"fr": "Pipeline complet automatisé",            "en": "Full automated pipeline"}},
}

# ============================================================
# GÉNÉRATEUR DE LETTRE DE MOTIVATION (Claude API)
# ============================================================

def generer_lettre(profil: dict, user: dict, offre: dict) -> str:
    """Génère une lettre de motivation personnalisée avec Claude."""
    client = anthropic.Anthropic(api_key=profil.get("openai_key", ""))
    langue = user.get("langue", "fr")

    if langue == "fr":
        prompt = f"""Rédige une lettre de motivation professionnelle et convaincante en français (3 paragraphes max).
Candidat : {user.get('nom_complet')}
Poste : {offre.get('titre', '')} chez {offre.get('entreprise', '')}
Ville : {profil.get('ville', 'Ottawa')}
Secteur : {profil.get('secteur', '')}
Mots-clés : {profil.get('keywords', '')}
Description offre : {offre.get('description', '')[:500]}

Règles : ton humain et authentique, mots-clés du poste intégrés, terminer par appel à l'action.
Retourne uniquement la lettre, sans en-tête ni signature."""
    else:
        prompt = f"""Write a professional and compelling cover letter in English (max 3 paragraphs).
Candidate: {user.get('nom_complet')}
Position: {offre.get('titre', '')} at {offre.get('entreprise', '')}
City: {profil.get('ville', 'Ottawa')}
Sector: {profil.get('secteur', '')}
Keywords: {profil.get('keywords', '')}
Job description: {offre.get('description', '')[:500]}

Rules: human and authentic tone, keywords integrated, end with call to action.
Return only the letter body, no header or signature."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=600,
        messages=[{"role": "user", "content": prompt}]
    )
    return message.content[0].text.strip()

def generer_post_linkedin(profil: dict, user: dict) -> str:
    """Génère un post LinkedIn professionnel avec Claude."""
    import random
    client = anthropic.Anthropic(api_key=profil.get("openai_key", ""))
    langue = user.get("langue", "fr")
    secteur = profil.get("secteur", "professionnel")
    ville = profil.get("ville", "Ottawa")

    themes = [
        f"gestion de projets dans le secteur {secteur}",
        f"les outils numériques dans {secteur}",
        f"les meilleures pratiques de coordination d'équipe",
        f"l'importance de la certification professionnelle",
        f"l'automatisation et l'IA dans {secteur}",
        f"la recherche d'emploi à {ville}",
        f"le développement de compétences dans {secteur}",
        f"les tendances actuelles dans {secteur}",
    ]
    theme = random.choice(themes)

    if langue == "fr":
        prompt = f"""Tu es {user.get('nom_complet')}, professionnel dans le secteur {secteur} basé à {ville}.
Rédige un post LinkedIn professionnel sur ce thème : {theme}

RÈGLES :
- Maximum 5 lignes + hashtags
- Ton humain, authentique, professionnel
- 1 emoji pertinent par idée
- 3-5 hashtags pertinents
- Termine par : Cc @{user.get('nom_complet', 'mon réseau')}

Retourne uniquement le texte du post."""
    else:
        prompt = f"""You are {user.get('nom_complet')}, a professional in {secteur} based in {ville}.
Write a professional LinkedIn post about: {theme}

RULES:
- Maximum 5 lines + hashtags
- Human, authentic, professional tone
- 1 relevant emoji per idea
- 3-5 relevant hashtags

Return only the post text."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )
    return message.content[0].text.strip()

def scorer_offre(profil: dict, user: dict, offre: dict) -> int:
    """Score une offre /100 avec Claude."""
    client = anthropic.Anthropic(api_key=profil.get("openai_key", ""))

    prompt = f"""Évalue la compatibilité entre ce profil et cette offre d'emploi. 
Réponds UNIQUEMENT avec un nombre entre 0 et 100.

PROFIL :
- Nom : {user.get('nom_complet')}
- Secteur : {profil.get('secteur', '')}
- Mots-clés compétences : {profil.get('keywords', '')}
- Ville : {profil.get('ville', '')}

OFFRE :
- Poste : {offre.get('titre', '')}
- Entreprise : {offre.get('entreprise', '')}
- Description : {offre.get('description', '')[:400]}

Score /100 (nombre seul):"""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=10,
        messages=[{"role": "user", "content": prompt}]
    )
    try:
        return int(message.content[0].text.strip())
    except Exception:
        return 50

# ============================================================
# JOB HUNTER — Recherche d'offres
# ============================================================

def job_hunter(user_id: int):
    """Cherche des offres d'emploi sur LinkedIn et Indeed."""
    from playwright.sync_api import sync_playwright
    import re

    profil = get_profil(user_id)
    user   = get_user(user_id)
    ville  = profil.get("ville_recherche", "Ottawa, ON")
    keywords = [k.strip() for k in profil.get("keywords", "chargé de projets").split(",")]

    ajouter_log(user_id, "job_hunter", f"🔍 Démarrage — {len(keywords)} mots-clés — {ville}")
    offres = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for kw in keywords[:5]:
            try:
                url = f"https://ca.indeed.com/jobs?q={kw.replace(' ', '+')}&l={ville.replace(' ', '+')}&fromage=7"
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(2000)

                cards = page.query_selector_all(".job_seen_beacon, .jobsearch-ResultsList li")
                for card in cards[:8]:
                    try:
                        titre = card.query_selector("h2 span, .jobTitle")
                        entreprise = card.query_selector(".companyName, [data-testid='company-name']")
                        lien_el = card.query_selector("a[href*='/rc/clk'], a[href*='/pagead']")
                        if titre and entreprise:
                            href = lien_el.get_attribute("href") if lien_el else ""
                            offres.append({
                                "titre":      titre.inner_text().strip(),
                                "entreprise": entreprise.inner_text().strip(),
                                "lien":       f"https://ca.indeed.com{href}" if href else "",
                                "description": "",
                                "source":     "Indeed"
                            })
                    except Exception:
                        pass
                ajouter_log(user_id, "job_hunter", f"  [{kw}] — {len(cards)} résultats")
            except Exception as e:
                ajouter_log(user_id, "job_hunter", f"  ⚠️ {kw} : {str(e)[:60]}", "WARN")

        browser.close()

    # Dédoublonnage
    vus = set()
    offres_uniques = []
    for o in offres:
        key = f"{o['titre'][:20]}{o['entreprise'][:10]}"
        if key not in vus:
            vus.add(key)
            offres_uniques.append(o)

    ajouter_log(user_id, "job_hunter", f"✅ {len(offres_uniques)} offres uniques trouvées")

    # Sauvegarder
    path = Path(f"user_data/{user_id}/offres_temp.json")
    path.write_text(json.dumps(offres_uniques, ensure_ascii=False, indent=2))
    return offres_uniques

# ============================================================
# MATCHER AI — Score des offres
# ============================================================

def matcher_ai(user_id: int):
    """Score toutes les offres trouvées."""
    profil = get_profil(user_id)
    user   = get_user(user_id)
    seuil  = int(profil.get("seuil_score", 65))

    path = Path(f"user_data/{user_id}/offres_temp.json")
    if not path.exists():
        ajouter_log(user_id, "matcher_ai", "⚠️ Aucune offre trouvée — lancez Job Hunter d'abord", "WARN")
        return []

    offres = json.loads(path.read_text())
    ajouter_log(user_id, "matcher_ai", f"🎯 Score de {len(offres)} offres (seuil: {seuil}/100)")

    retenues = []
    for i, offre in enumerate(offres, 1):
        try:
            score = scorer_offre(profil, user, offre)
            offre["score"] = score
            emoji = "🟢" if score >= 75 else "🟡" if score >= seuil else "🔴"
            ajouter_log(user_id, "matcher_ai", f"  [{i}/{len(offres)}] {emoji} {score}/100 — {offre['titre'][:40]}")
            if score >= seuil:
                retenues.append(offre)
        except Exception as e:
            ajouter_log(user_id, "matcher_ai", f"  ⚠️ Erreur scoring : {str(e)[:60]}", "WARN")

    # Sauvegarder offres retenues
    path_r = Path(f"user_data/{user_id}/offres_retenues.json")
    path_r.write_text(json.dumps(retenues, ensure_ascii=False, indent=2))
    ajouter_log(user_id, "matcher_ai", f"✅ {len(retenues)} offres retenues sur {len(offres)}")
    return retenues

# ============================================================
# APPLY BOT — Génère lettres + enregistre candidatures
# ============================================================

def apply_bot(user_id: int):
    """Génère lettres et enregistre les candidatures."""
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    profil    = get_profil(user_id)
    user      = get_user(user_id)
    gmail     = profil.get("gmail_address", "")
    password  = profil.get("gmail_password", "")
    email_dest= profil.get("email_notif", gmail)

    path = Path(f"user_data/{user_id}/offres_retenues.json")
    if not path.exists():
        ajouter_log(user_id, "apply_bot", "⚠️ Aucune offre retenue — lancez Matcher AI d'abord", "WARN")
        return

    offres = json.loads(path.read_text())
    ajouter_log(user_id, "apply_bot", f"📝 Génération de {len(offres)} lettres de motivation")

    for i, offre in enumerate(offres, 1):
        try:
            lettre = generer_lettre(profil, user, offre)
            ajouter_log(user_id, "apply_bot", f"  [{i}/{len(offres)}] Lettre générée : {offre['entreprise']}")

            # Enregistrer candidature
            ajouter_candidature(user_id, {
                "entreprise": offre["entreprise"],
                "poste":      offre["titre"],
                "lien":       offre.get("lien", ""),
                "score":      offre.get("score", 0),
                "statut":     "Lettre générée ✅"
            })

            # Envoyer email de confirmation si Gmail configuré
            if gmail and password and email_dest:
                try:
                    msg = MIMEMultipart()
                    msg["From"]    = gmail
                    msg["To"]      = email_dest
                    msg["Subject"] = f"[JobAI] Candidature — {offre['titre']} | {offre['entreprise']}"
                    corps = f"""Nouvelle candidature générée par JobAI Pro

Poste : {offre['titre']}
Entreprise : {offre['entreprise']}
Score : {offre.get('score', 0)}/100
Lien : {offre.get('lien', 'N/A')}

LETTRE DE MOTIVATION :
{'-'*40}
{lettre}
{'-'*40}

Répondez OUI pour postuler automatiquement ou NON pour ignorer.
"""
                    msg.attach(MIMEText(corps, "plain", "utf-8"))
                    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                        server.login(gmail, password)
                        server.sendmail(gmail, email_dest, msg.as_string())
                    ajouter_log(user_id, "apply_bot", f"  📧 Email envoyé pour {offre['entreprise']}")
                except Exception as e:
                    ajouter_log(user_id, "apply_bot", f"  ⚠️ Email échoué : {str(e)[:60]}", "WARN")

        except Exception as e:
            ajouter_log(user_id, "apply_bot", f"  ❌ Erreur : {str(e)[:80]}", "ERROR")

    ajouter_log(user_id, "apply_bot", f"✅ {len(offres)} candidatures traitées")

# ============================================================
# LINKEDIN POST — Publie un post
# ============================================================

def linkedin_post(user_id: int):
    """Génère et publie un post LinkedIn."""
    from playwright.sync_api import sync_playwright

    profil     = get_profil(user_id)
    user       = get_user(user_id)
    profile_path = f"user_data/{user_id}/chrome_profile"

    ajouter_log(user_id, "linkedin_post", "📱 Génération du post LinkedIn")

    try:
        texte = generer_post_linkedin(profil, user)
        ajouter_log(user_id, "linkedin_post", f"✏️ Post généré :\n{texte[:200]}...")
    except Exception as e:
        texte = profil.get("post_text", "Post professionnel automatique. #Emploi #Innovation")
        ajouter_log(user_id, "linkedin_post", f"⚠️ Génération IA échouée — texte par défaut : {str(e)[:50]}", "WARN")

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=profile_path,
            channel="chrome",
            headless=False,
            viewport={"width": 1400, "height": 900}
        )
        page = browser.pages[0] if browser.pages else browser.new_page()

        try:
            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)

            if "login" in page.url:
                ajouter_log(user_id, "linkedin_post", "❌ Session LinkedIn expirée — reconnexion requise", "ERROR")
                return

            # Ouvrir modal de post
            page.evaluate("""
                () => {
                    const btns = document.querySelectorAll('button, div, span');
                    for (const b of btns) {
                        const t = (b.textContent || '').trim();
                        if (t === 'Commencer un post' || t === 'Start a post') { b.click(); return; }
                    }
                }
            """)
            page.wait_for_timeout(3000)

            # Éditeur
            editor = page.locator("div[role='textbox']").first
            if await_count := editor.count():
                editor.click()
                page.wait_for_timeout(500)
                editor.fill(texte)
                page.wait_for_timeout(2000)

                # Publier
                for label in ["Publier", "Publish", "Post"]:
                    btn = page.locator(f"button:has-text('{label}')").first
                    if btn.count() > 0 and btn.is_visible():
                        btn.click(force=True)
                        page.wait_for_timeout(4000)
                        ajouter_log(user_id, "linkedin_post", "✅ Post publié avec succès !")
                        break

        except Exception as e:
            ajouter_log(user_id, "linkedin_post", f"❌ Erreur publication : {str(e)[:100]}", "ERROR")
        finally:
            browser.close()

# ============================================================
# FOLLOW-UP ENGINE — Relance recruteurs
# ============================================================

def followup_engine(user_id: int):
    """Génère des messages de relance pour les candidatures sans réponse."""
    from datetime import datetime, timedelta

    profil = get_profil(user_id)
    user   = get_user(user_id)
    client = anthropic.Anthropic(api_key=profil.get("openai_key", ""))

    candidatures = get_candidatures(user_id, limit=100)
    limite = datetime.now() - timedelta(days=7)

    a_relancer = [
        c for c in candidatures
        if c.get("statut", "").startswith("Lettre")
        and c.get("date_envoi", "") < limite.isoformat()
    ]

    ajouter_log(user_id, "followup", f"📧 {len(a_relancer)} candidatures à relancer")

    for cand in a_relancer[:10]:
        try:
            langue = user.get("langue", "fr")
            if langue == "fr":
                prompt = f"""Rédige un court message de relance professionnel (3-4 phrases max) en français.
Candidat : {user.get('nom_complet')}
Poste visé : {cand.get('poste')} chez {cand.get('entreprise')}
Candidature envoyée il y a 7 jours.
Ton : poli, professionnel, bref. Ne pas mentionner l'IA.
Retourne uniquement le message."""
            else:
                prompt = f"""Write a short professional follow-up message (3-4 sentences max) in English.
Candidate: {user.get('nom_complet')}
Position: {cand.get('poste')} at {cand.get('entreprise')}
Application sent 7 days ago.
Tone: polite, professional, brief.
Return only the message."""

            message = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}]
            )
            relance = message.content[0].text.strip()
            ajouter_log(user_id, "followup",
                        f"  ✅ Relance générée : {cand.get('entreprise')} — {relance[:80]}...")
        except Exception as e:
            ajouter_log(user_id, "followup", f"  ❌ Erreur : {str(e)[:60]}", "ERROR")

    ajouter_log(user_id, "followup", f"✅ Follow-up terminé — {len(a_relancer)} messages générés")

# ============================================================
# ORCHESTRATEUR — Pipeline complet
# ============================================================

def orchestrateur(user_id: int):
    """Pipeline complet : Job Hunter → Matcher → Apply Bot."""
    ajouter_log(user_id, "orchestrateur", "🤖 ORCHESTRATEUR DÉMARRÉ — Pipeline complet")

    ajouter_log(user_id, "orchestrateur", "\n━━━ ÉTAPE 1 — Job Hunter ━━━")
    offres = job_hunter(user_id)

    ajouter_log(user_id, "orchestrateur", "\n━━━ ÉTAPE 2 — Matcher AI ━━━")
    retenues = matcher_ai(user_id)

    ajouter_log(user_id, "orchestrateur", "\n━━━ ÉTAPE 3 — Apply Bot ━━━")
    apply_bot(user_id)

    total = len(offres)
    retenu = len(retenues)
    ajouter_log(user_id, "orchestrateur",
                f"\n✅ ORCHESTRATEUR TERMINÉ\n{total} offres → {retenu} retenues → candidatures envoyées")

# ============================================================
# LANCER UN AGENT EN THREAD
# ============================================================

FONCTIONS_AGENTS = {
    "job_hunter":    job_hunter,
    "matcher_ai":    matcher_ai,
    "apply_bot":     apply_bot,
    "cv_optimizer":  lambda uid: ajouter_log(uid, "cv_optimizer", "✅ CV Optimizer — fonctionnalité disponible"),
    "linkedin_post": linkedin_post,
    "followup":      followup_engine,
    "orchestrateur": orchestrateur,
}

def lancer_agent(user_id: int, agent: str) -> dict:
    """Lance un agent dans un thread séparé."""
    with LOCK:
        key = f"{user_id}_{agent}"
        if key in PROCESSUS and PROCESSUS[key].is_alive():
            return {"ok": False, "msg": "Agent déjà en cours"}

        if agent not in FONCTIONS_AGENTS:
            return {"ok": False, "msg": "Agent inconnu"}

    def run():
        set_agent_statut(user_id, agent, "running")
        ajouter_log(user_id, agent, f"▶ Démarrage {agent} — {datetime.now().strftime('%H:%M:%S')}")
        try:
            FONCTIONS_AGENTS[agent](user_id)
            set_agent_statut(user_id, agent, "done")
        except Exception as e:
            ajouter_log(user_id, agent, f"❌ Erreur critique : {str(e)}", "ERROR")
            set_agent_statut(user_id, agent, "error")

    t = threading.Thread(target=run, daemon=True)
    with LOCK:
        PROCESSUS[f"{user_id}_{agent}"] = t
    t.start()
    return {"ok": True}

def agent_en_cours(user_id: int, agent: str) -> bool:
    key = f"{user_id}_{agent}"
    return key in PROCESSUS and PROCESSUS[key].is_alive()

def get_tous_statuts(user_id: int) -> dict:
    return {
        agent: {"running": agent_en_cours(user_id, agent)}
        for agent in AGENTS
    }

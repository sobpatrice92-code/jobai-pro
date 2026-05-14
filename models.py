"""
JobAI Pro — Modèles de base de données
SQLite + isolation complète par utilisateur
"""

import sqlite3, hashlib, os, secrets
from datetime import datetime
from pathlib import Path

DB_PATH = "jobai.db"

# ============================================================
# INITIALISATION BASE DE DONNÉES
# ============================================================

def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    # Table utilisateurs
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            email       TEXT    UNIQUE NOT NULL,
            password    TEXT    NOT NULL,
            nom_complet TEXT    NOT NULL,
            langue      TEXT    DEFAULT 'fr',
            created_at  TEXT    DEFAULT (datetime('now')),
            last_login  TEXT,
            actif       INTEGER DEFAULT 1
        )
    """)

    # Table profils (infos emploi par utilisateur)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS profils (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER UNIQUE NOT NULL,
            telephone       TEXT,
            ville           TEXT    DEFAULT 'Ottawa',
            province        TEXT    DEFAULT 'Ontario',
            pays            TEXT    DEFAULT 'Canada',
            linkedin_url    TEXT,
            secteur         TEXT,
            keywords        TEXT    DEFAULT 'chargé de projets,coordinateur,technicien',
            ville_recherche TEXT    DEFAULT 'Ottawa, ON',
            seuil_score     INTEGER DEFAULT 65,
            openai_key      TEXT,
            gmail_address   TEXT,
            gmail_password  TEXT,
            email_notif     TEXT,
            cv_filename     TEXT,
            post_text       TEXT,
            heure_orchestrateur TEXT DEFAULT '09:00',
            heure_post      TEXT DEFAULT '12:00',
            heure_followup  TEXT DEFAULT '10:00',
            updated_at      TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Table candidatures
    cur.execute("""
        CREATE TABLE IF NOT EXISTS candidatures (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            entreprise  TEXT,
            poste       TEXT,
            lien        TEXT,
            score       INTEGER,
            statut      TEXT    DEFAULT 'En attente',
            date_envoi  TEXT    DEFAULT (datetime('now')),
            date_reponse TEXT,
            notes       TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Table logs agents
    cur.execute("""
        CREATE TABLE IF NOT EXISTS agent_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            agent       TEXT    NOT NULL,
            message     TEXT,
            niveau      TEXT    DEFAULT 'INFO',
            created_at  TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Table sessions agents (état en cours)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS agent_sessions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            agent       TEXT    NOT NULL,
            statut      TEXT    DEFAULT 'idle',
            pid         INTEGER,
            started_at  TEXT,
            finished_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Table statistiques hebdomadaires
    cur.execute("""
        CREATE TABLE IF NOT EXISTS stats_hebdo (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER NOT NULL,
            semaine         TEXT    NOT NULL,
            offres_trouvees INTEGER DEFAULT 0,
            candidatures    INTEGER DEFAULT 0,
            easy_apply      INTEGER DEFAULT 0,
            posts_linkedin  INTEGER DEFAULT 0,
            reponses        INTEGER DEFAULT 0,
            entretiens      INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    con.commit()
    con.close()
    print("✅ Base de données initialisée")

# ============================================================
# GESTION UTILISATEURS
# ============================================================

def hash_password(password: str) -> str:
    salt = "jobai_salt_2024"
    return hashlib.sha256(f"{salt}{password}".encode()).hexdigest()

def creer_utilisateur(email: str, password: str, nom_complet: str, langue: str = "fr") -> dict:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    try:
        cur.execute(
            "INSERT INTO users (email, password, nom_complet, langue) VALUES (?, ?, ?, ?)",
            (email.lower().strip(), hash_password(password), nom_complet, langue)
        )
        user_id = cur.lastrowid
        # Créer profil vide
        cur.execute("INSERT INTO profils (user_id) VALUES (?)", (user_id,))
        # Créer dossier utilisateur
        Path(f"user_data/{user_id}").mkdir(parents=True, exist_ok=True)
        Path(f"user_data/{user_id}/logs").mkdir(exist_ok=True)
        Path(f"user_data/{user_id}/cv").mkdir(exist_ok=True)
        Path(f"user_data/{user_id}/candidatures").mkdir(exist_ok=True)
        con.commit()
        return {"ok": True, "user_id": user_id}
    except sqlite3.IntegrityError:
        return {"ok": False, "error": "Email déjà utilisé"}
    finally:
        con.close()

def authentifier(email: str, password: str) -> dict:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute(
        "SELECT * FROM users WHERE email=? AND password=? AND actif=1",
        (email.lower().strip(), hash_password(password))
    )
    user = cur.fetchone()
    if user:
        cur.execute("UPDATE users SET last_login=datetime('now') WHERE id=?", (user["id"],))
        con.commit()
        con.close()
        return {"ok": True, "user": dict(user)}
    con.close()
    return {"ok": False, "error": "Email ou mot de passe incorrect"}

def get_user(user_id: int) -> dict:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("SELECT * FROM users WHERE id=?", (user_id,))
    user = cur.fetchone()
    con.close()
    return dict(user) if user else {}

# ============================================================
# GESTION PROFILS
# ============================================================

def get_profil(user_id: int) -> dict:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("SELECT * FROM profils WHERE user_id=?", (user_id,))
    profil = cur.fetchone()
    con.close()
    return dict(profil) if profil else {}

def sauvegarder_profil(user_id: int, data: dict) -> bool:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    champs = [
        "telephone", "ville", "province", "pays", "linkedin_url", "secteur",
        "keywords", "ville_recherche", "seuil_score", "openai_key",
        "gmail_address", "gmail_password", "email_notif", "post_text",
        "heure_orchestrateur", "heure_post", "heure_followup"
    ]
    vals = [data.get(c, "") for c in champs]
    vals.append(datetime.now().isoformat())
    vals.append(user_id)
    set_clause = ", ".join(f"{c}=?" for c in champs) + ", updated_at=?"
    cur.execute(f"UPDATE profils SET {set_clause} WHERE user_id=?", vals)
    con.commit()
    con.close()
    return True

def sauvegarder_cv_filename(user_id: int, filename: str):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("UPDATE profils SET cv_filename=? WHERE user_id=?", (filename, user_id))
    con.commit()
    con.close()

# ============================================================
# CANDIDATURES
# ============================================================

def ajouter_candidature(user_id: int, data: dict) -> int:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("""
        INSERT INTO candidatures (user_id, entreprise, poste, lien, score, statut)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, data.get("entreprise"), data.get("poste"),
          data.get("lien"), data.get("score", 0), data.get("statut", "Postulé ✅")))
    cid = cur.lastrowid
    con.commit()
    con.close()
    return cid

def get_candidatures(user_id: int, limit: int = 50) -> list:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("""
        SELECT * FROM candidatures WHERE user_id=?
        ORDER BY date_envoi DESC LIMIT ?
    """, (user_id, limit))
    rows = [dict(r) for r in cur.fetchall()]
    con.close()
    return rows

def get_stats(user_id: int) -> dict:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) as total FROM candidatures WHERE user_id=?", (user_id,))
    total = cur.fetchone()["total"]
    cur.execute("SELECT COUNT(*) as easy FROM candidatures WHERE user_id=? AND statut LIKE '%✅%'", (user_id,))
    easy = cur.fetchone()["easy"]
    cur.execute("SELECT COUNT(*) as entretiens FROM candidatures WHERE user_id=? AND statut LIKE '%Entretien%'", (user_id,))
    entretiens = cur.fetchone()["entretiens"]
    con.close()
    return {"total": total, "easy_apply": easy, "entretiens": entretiens}

# ============================================================
# LOGS
# ============================================================

def ajouter_log(user_id: int, agent: str, message: str, niveau: str = "INFO"):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        "INSERT INTO agent_logs (user_id, agent, message, niveau) VALUES (?, ?, ?, ?)",
        (user_id, agent, message, niveau)
    )
    # Garder seulement les 500 derniers logs par utilisateur
    cur.execute("""
        DELETE FROM agent_logs WHERE user_id=? AND id NOT IN (
            SELECT id FROM agent_logs WHERE user_id=? ORDER BY id DESC LIMIT 500
        )
    """, (user_id, user_id))
    con.commit()
    con.close()

def get_logs(user_id: int, agent: str = None, limit: int = 100) -> list:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    if agent:
        cur.execute("""
            SELECT * FROM agent_logs WHERE user_id=? AND agent=?
            ORDER BY id DESC LIMIT ?
        """, (user_id, agent, limit))
    else:
        cur.execute("""
            SELECT * FROM agent_logs WHERE user_id=?
            ORDER BY id DESC LIMIT ?
        """, (user_id, limit))
    rows = [dict(r) for r in cur.fetchall()]
    con.close()
    return rows

# ============================================================
# SESSIONS AGENTS
# ============================================================

def set_agent_statut(user_id: int, agent: str, statut: str, pid: int = None):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT id FROM agent_sessions WHERE user_id=? AND agent=?", (user_id, agent))
    existing = cur.fetchone()
    if existing:
        if statut == "running":
            cur.execute("""
                UPDATE agent_sessions SET statut=?, pid=?, started_at=datetime('now'), finished_at=NULL
                WHERE user_id=? AND agent=?
            """, (statut, pid, user_id, agent))
        else:
            cur.execute("""
                UPDATE agent_sessions SET statut=?, finished_at=datetime('now')
                WHERE user_id=? AND agent=?
            """, (statut, user_id, agent))
    else:
        cur.execute("""
            INSERT INTO agent_sessions (user_id, agent, statut, pid, started_at)
            VALUES (?, ?, ?, ?, datetime('now'))
        """, (user_id, agent, statut, pid))
    con.commit()
    con.close()

def get_agent_statuts(user_id: int) -> dict:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur.execute("SELECT agent, statut, started_at FROM agent_sessions WHERE user_id=?", (user_id,))
    rows = {r["agent"]: {"statut": r["statut"], "started_at": r["started_at"]} for r in cur.fetchall()}
    con.close()
    return rows

if __name__ == "__main__":
    init_db()
    print("✅ Modèles OK")

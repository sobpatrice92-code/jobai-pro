# Connexion Claude Desktop ↔ Revit 2026 (mcp-server-for-revit)

Ce dossier contient le fichier `claude_desktop_config.json` prêt à copier.
Ces étapes se font sur votre PC Windows, là où Claude Desktop et Revit sont installés.

## Prérequis
- Node.js installé (commande `npx` disponible). Vérifier dans un terminal : `npx -v`
- Le complément « mcp-servers-for-revit » installé dans Revit 2026

## Étape 1 : ouvrir le fichier de configuration
1. Ouvrir Claude Desktop et se connecter.
2. Menu **Settings** → **Developer** → **Edit Config**.
3. Un dossier s'ouvre avec `claude_desktop_config.json` sélectionné.
   Chemin habituel : `%APPDATA%\Claude\claude_desktop_config.json`
4. Clic droit → **Ouvrir avec** → **Bloc-notes**.

## Étape 2 : coller la configuration
- Si le fichier est vide ou contient seulement `{}` : remplacer tout son contenu
  par celui de `claude_desktop_config.json` (ce dossier), puis **Ctrl + S**.
- S'il contient déjà d'autres serveurs : ne rien modifier, copier son contenu
  et me l'envoyer, je renvoie le fichier complet fusionné.

## Étape 3 : redémarrer Claude Desktop
Clic droit sur l'icône Claude près de l'horloge → **Quitter**, puis relancer.
Fermer la fenêtre avec la croix ne suffit pas.

## Étape 4 : démarrer Revit 2026
1. Lancer Revit. Si un avertissement de complément apparaît : **Always Load**.
2. Ouvrir un projet (une copie de préférence).
3. Ruban → onglet **mcp-servers-for-revit** → **Settings** : cocher les commandes
   voulues, puis **Save**. Au début, laisser `send_code_to_revit` et
   `delete_element` décochées.

## Étape 5 : tester
Dans Claude Desktop, nouvelle conversation : « teste la connexion Revit ».
Une boîte de dialogue de salutation doit apparaître dans Revit.

## Dépannage rapide
- **Pas d'icône marteau / serveur absent dans Claude** : fichier JSON invalide
  (virgule ou accolade manquante) ou Claude non redémarré complètement.
- **`npx` introuvable** : installer Node.js LTS depuis nodejs.org, puis redémarrer.
- **Revit ne répond pas** : vérifier que le projet est ouvert et que le serveur
  est démarré depuis l'onglet mcp-servers-for-revit.

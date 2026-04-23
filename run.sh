#!/usr/bin/env bash
set -e

echo "╔══════════════════════════════════════╗"
echo "║    Kick Clip Automation — démarrage  ║"
echo "╚══════════════════════════════════════╝"
echo ""

# ── Pré-requis : FFmpeg ───────────────────────────────────────────────────────
if ! command -v ffmpeg &>/dev/null; then
  echo "[ERREUR] FFmpeg introuvable. Installez-le avec :"
  echo "         sudo apt install ffmpeg   (Debian/Ubuntu)"
  echo "         brew install ffmpeg       (macOS)"
  exit 1
fi
echo "[OK] FFmpeg : $(ffmpeg -version 2>&1 | head -1 | cut -d' ' -f3)"

# ── Pré-requis : Python ───────────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
  echo "[ERREUR] Python 3 introuvable."
  exit 1
fi
echo "[OK] Python : $(python3 --version)"

# ── Variables d'environnement ─────────────────────────────────────────────────
if [ -f .env ]; then
  # shellcheck disable=SC2046
  export $(grep -v '^#' .env | xargs)
  echo "[OK] Fichier .env chargé"
else
  echo "[INFO] Pas de .env — hook IA désactivé (fonctionnement sans clé API)"
fi

# ── Dépendances Python ────────────────────────────────────────────────────────
echo ""
echo "[*] Installation / vérification des dépendances Python…"
pip install -r requirements.txt -q --disable-pip-version-check

# ── Création des dossiers de travail ─────────────────────────────────────────
mkdir -p downloads processed

# ── Lancement du serveur ──────────────────────────────────────────────────────
PORT="${PORT:-5000}"
echo ""
echo "[*] Serveur disponible sur : http://localhost:${PORT}"
echo "[*] Arrêtez avec Ctrl+C"
echo ""
python3 app.py

#!/usr/bin/env bash
set -euo pipefail

# ==========================================
# E-COMMERCE AUTOMATION
# GitHub Deployment Script (SSH)
# ==========================================

REPO_DIR="/home/project/e-commerce-automation"

REPO_SSH="git@github.com:khalidPro2025/e-commerce-automation.git"

BRANCH="main"

# Couleurs
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

info() { echo -e "${BLUE}[INFO]${NC} $*"; }
ok() { echo -e "${GREEN}[OK]${NC} $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $*"; }
err() { echo -e "${RED}[ERROR]${NC} $*" >&2; }

echo "========================================"
echo " E-COMMERCE AUTOMATION"
echo " GitHub SSH Deployment"
echo "========================================"

# 1. Vérifier le projet
if [ ! -d "$REPO_DIR" ]; then
    err "Dossier introuvable : $REPO_DIR"
    exit 1
fi

cd "$REPO_DIR"

# 2. Initialiser Git si nécessaire
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    info "Initialisation du dépôt Git..."
    git init
fi

# 3. Configurer la branche principale
git branch -M "$BRANCH"

# 4. Configurer le dépôt distant
CURRENT_URL="$(git remote get-url origin 2>/dev/null || true)"

if [ -z "$CURRENT_URL" ]; then
    info "Ajout du dépôt GitHub..."
    git remote add origin "$REPO_SSH"

elif [ "$CURRENT_URL" != "$REPO_SSH" ]; then
    warn "Remote différente détectée : $CURRENT_URL"
    err "Vérifie le dépôt avant de modifier origin."
    exit 1
fi

# 5. Vérifier SSH
info "Vérification SSH GitHub..."

set +e
SSH_OUT="$(ssh -o BatchMode=yes \
    -o StrictHostKeyChecking=yes \
    -T git@github.com 2>&1)"
SSH_RC=$?
set -e

if [[ "$SSH_OUT" != *"successfully authenticated"* ]]; then
    err "Authentification SSH échouée."
    echo "$SSH_OUT"
    exit 1
fi

ok "Authentification SSH réussie."

# 6. Vérifier les fichiers sensibles
info "Vérification des secrets..."

if ! git check-ignore -q .env; then
    err "Le fichier .env n'est pas ignoré par Git."
    exit 1
fi

# 7. Afficher les modifications
info "État du projet..."
git status --short

# 8. Ajouter les fichiers
info "Préparation du commit..."
git add .

# 9. Vérifier les fichiers indexés
if git diff --cached --name-only | grep -E '(^|/)\.env$'; then
    err "Un fichier .env est indexé. Publication annulée."
    exit 1
fi

# 10. Créer le commit
if git diff --cached --quiet; then
    warn "Aucune modification à enregistrer."
else
    MESSAGE="${1:-Initial commit - E-commerce Automation}"

    git commit -m "$MESSAGE"

    ok "Commit créé."
fi

# 11. Vérifier la branche distante
info "Vérification du dépôt distant..."

git fetch origin "$BRANCH" 2>/dev/null || true

if git rev-parse --verify "origin/$BRANCH" >/dev/null 2>&1; then

    info "Synchronisation avec GitHub..."

    git pull --rebase origin "$BRANCH"
fi

# 12. Publier sur GitHub
info "Publication du projet..."

git push -u origin "$BRANCH"

echo "========================================"
echo " PUBLICATION TERMINÉE"
echo "========================================"

ok "Projet publié sur GitHub."

echo "Repository :"
echo "https://github.com/khalidPro2025/e-commerce
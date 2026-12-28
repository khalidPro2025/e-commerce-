#!/usr/bin/env bash
set -euo pipefail

# ==========================================
# E-COMMERCE AUTOMATION
# GitHub Deployment Script (SSH)
# ==========================================

REPO_DIR="/opt/e-commerce-"

REPO_SSH="git@github.com:khalidPro2025/e-commerce-.git"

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

# 4. Configurer le dépôt distant (HTTPS ou SSH du même dépôt accepté, passage en SSH)
CURRENT_URL="$(git remote get-url origin 2>/dev/null || true)"

if [ -z "$CURRENT_URL" ]; then
    info "Ajout du dépôt GitHub..."
    git remote add origin "$REPO_SSH"

elif [ "$CURRENT_URL" != "$REPO_SSH" ]; then
    case "$CURRENT_URL" in
        https://github.com/khalidPro2025/e-commerce-|https://github.com/khalidPro2025/e-commerce-.git)
            info "Origine HTTPS détectée, passage en SSH..."
            git remote set-url origin "$REPO_SSH"
            ;;
        *)
            warn "Remote différente détectée : $CURRENT_URL"
            err "Vérifie le dépôt avant de modifier origin."
            exit 1
            ;;
    esac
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

for f in .env medusa-store/.env medusa-store/admin-credentials.txt; do
    if [ -e "$f" ] && ! git check-ignore -q "$f"; then
        err "Le fichier $f n'est pas ignoré par Git. Publication annulée."
        exit 1
    fi
done

# 7. Afficher les modifications
info "État du projet..."
git status --short

# 8. Ajouter les fichiers
info "Préparation du commit..."
git add .

# 9. Vérifier les fichiers indexés (secrets, dépendances, dossiers lourds)
if git diff --cached --name-only | grep -E '(^|/)(\.env|[^/]*credentials[^/]*|[^/]*\.(pem|key))$|(^|/)node_modules/|(^|/)\.medusa/'; then
    err "Fichier sensible ou dépendance indexé. Publication annulée (git reset pour annuler l'index)."
    exit 1
fi

# 10. Créer le commit
if git diff --cached --quiet; then
    warn "Aucune modification à enregistrer."
else
    MESSAGE="${1:-Update e-commerce project}"

    git commit -m "$MESSAGE"

    ok "Commit créé."
fi

# 11. Synchroniser avec la branche distante
info "Vérification du dépôt distant..."

git fetch origin "$BRANCH"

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
echo "https://github.com/khalidPro2025/e-commerce-"

# Imane Shop — Boutique en ligne (Medusa.js)

Boutique en ligne construite avec Medusa.js (backend, administration), PostgreSQL, Redis, Docker Compose et Traefik pour le TLS.

## Composants

| Service | Rôle | Port local | URL publique (après DNS) |
|---|---|---|---|
| `medusa-backend` | API Medusa et administration | 18000 | `https://api.senegalnature.com`, `https://admin.senegalnature.com/app` |
| `medusa-postgres` | Base de données | interne | — |
| `medusa-redis` | Cache et files | interne | — |
| `shop-storefront` | Boutique Next.js | 18010 | `https://shop.senegalnature.com` |

Réseaux Docker : `e-commerce-_back` (services internes), `proxy` (Traefik).

## Déploiement

1. Créer les enregistrements DNS A (DNS only) vers `191.45.1.107` : `shop`, `admin`, `api`, `logistique`, `supervision` pour `senegalnature.com`.
2. Démarrer le backend : `cd medusa-store && docker compose up -d`.
3. Démarrer la boutique : `docker compose -f shop.compose.yaml up -d --force-recreate`.
4. Vérifier : `curl -sk https://api.senegalnature.com/health` (200 attendu).

## Vérifications locales (sans DNS)

```
curl -sk --resolve shop.senegalnature.com:443:127.0.0.1 https://shop.senegalnature.com/fr
curl -sk --resolve admin.senegalnature.com:443:127.0.0.1 https://admin.senegalnature.com/app
```

## Fichiers à ne pas publier

Les secrets (`.env`, `admin-credentials.txt`), `node_modules`, `.medusa` et le dossier `storefront/` avec `.env.local` sont exclus par `.gitignore`.

## État

- Backend Medusa, admin et API : fonctionnels.
- Boutique : en ligne avec le titre « Imane Shop ».
- Pas encore fait : authentification client (Better Auth), harmonisation des pages produits et du pied de page, interfaces logistique et supervision.

# Imane Shop : boutique, administration et logistique

Projet e-commerce sur VPS Ubuntu 24.04 : boutique Next.js « Imane Shop », backend Medusa, API de commandes et de stocks (FastAPI, Redis, worker, watcher Excel) et interface logistique.

## Accès publics (après création des DNS)

| Service | URL | Protection |
|---|---|---|
| Boutique | `https://shop.senegalnature.com/fr` | Publique |
| Administration Medusa | `https://admin.senegalnature.com/app` | Compte administrateur Medusa |
| API Medusa | `https://api.senegalnature.com` | Publique (API Medusa) |
| Logistique | `https://logistique.senegalnature.com` | Identifiant et mot de passe (fichier `logistique/acces-admin.txt`, hors Git) |
| API commandes | `https://logistique.senegalnature.com/api` | Mot de passe logistique ; nginx ajoute l'en-tête `X-API-Key` |

L'API commandes est aussi routée sur `commandes.senegalnature.com` (en attente de DNS public et de certificat).

## Composants

| Service | Fichier | Port interne | État |
|---|---|---|---|
| `shop-storefront` | `medusa-store/shop.compose.yaml` | 18010 | En ligne |
| `medusa-backend` | `medusa-store/compose.yaml` | 18000 | En ligne |
| `logistique-web` | `logistique/compose.yaml` + `logistique/nginx/` | 80 | En ligne (authentification et proxy de l'API) |
| `e-commerce--api-1` | `compose.yaml` + `compose.override.yaml` | 8000 | En ligne |
| `e-commerce--worker-1` | `compose.yaml` | interne | En ligne |
| `e-commerce--watcher-1` | `compose.yaml` | interne | À surveiller |

Réseaux Docker : `ecommerce_back` (services internes) et `proxy` (Traefik, externe).

## Déploiement

1. DNS `A` vers `191.45.1.107` pour `shop`, `admin`, `api`, `logistique` et `commandes` (sur `senegalnature.com`).
2. Backend : `cd medusa-store && docker compose up -d`.
3. Boutique : `cd medusa-store && docker compose -f shop.compose.yaml up -d --force-recreate`.
4. Logistique : `cd logistique && docker compose up -d`.
5. API, worker et watcher : `cd /opt/e-commerce- && docker compose up -d api worker watcher`.

## Routes de l'API commandes

Toutes les routes sauf `/health` exigent l'en-tête `X-API-Key` :

- `GET /health`
- `POST /sync/{task}` avec `task` = `excel-export`, `orders-push`, `orders-reconcile`, `stock-pull`, `stock-push`
- `GET /export/commandes.xlsx`
- `POST /import/excel`
- `GET /admin/dlq`
- `GET /admin/stats`, `GET /admin/orders`, `GET /admin/stocks`
- `POST /admin/orders/{id}/confirm` : passe la commande en `completed` puis la synchronise vers Medusa
- `POST /admin/orders/{id}/tracking` avec `{"tracking": "..."}` : crée l'expédition dans Medusa

## Vérifications

```
curl -sk -u "logistique:MOT_DE_PASSE" https://logistique.senegalnature.com/api/health
curl -sk -u "logistique:MOT_DE_PASSE" https://logistique.senegalnature.com/api/admin/dlq
```

Sans DNS public, ajoutez dans le fichier hosts de votre poste la ligne `191.45.1.107 logistique.senegalnature.com commandes.senegalnature.com api.senegalnature.com shop.senegalnature.com admin.senegalnature.com`.

## Sécurité

- Secrets exclus de Git : `.env`, `storefront/.env.local`, `node_modules`, `.medusa`.
- CORS : l'API accepte uniquement l'origine `https://logistique.senegalnature.com`.
- Clé API : à régénérer, car elle a été affichée lors de diagnostics.
- Clé secrète Medusa recréée (titre `logistique-sync`) : l'ancienne n'existait plus et bloquait la synchronisation des commandes.
- La logistique est protégée par authentification HTTP de base (`logistique/nginx/htpasswd`) ; nginx ajoute la clé API, que le navigateur ne voit jamais.
- `logistique/nginx/default.conf` contient la clé API en clair : à sortir de Git (variable d'environnement ou fichier hors dépôt).

## À faire

- Régénérer `API_KEY`, mettre à jour `logistique/nginx/default.conf`, puis redémarrer `api`, `worker` et `logistique-web`.
- Créer les DNS publics et obtenir un certificat pour `commandes.senegalnature.com`.
- Construire la supervision et l'authentification client (Better Auth).
- Harmoniser les pages produits et le menu de la boutique.

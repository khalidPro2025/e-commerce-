# Imane Shop : boutique, administration et logistique (Medusa.js + services Docker)

Projet e-commerce sur VPS Ubuntu 24.04 : boutique Next.js, backend Medusa, API de commandes et de stocks (FastAPI, Redis, worker) et interface logistique.

## Composants

| Service | Rôle | Port local | URL publique (après DNS) | État |
|---|---|---|---|---|
| `shop-storefront` (`medusa-store/shop.compose.yaml`) | Boutique Next.js « Imane Shop » | 18010 | `https://shop.senegalnature.com/fr` | En ligne |
| `medusa-backend` (`medusa-store/compose.yaml`) | API Medusa et administration | 18000 | `https://admin.senegalnature.com/app`, `https://api.senegalnature.com` | En ligne |
| `logistique-web` (`logistique/compose.yaml`) | Interface logistique (commandes, stocks, Excel) | 80 (réseau `proxy`) | `https://logistique.senegalnature.com` | Page servie, protection admin à faire |
| `e-commerce--api-1` (`api/`) | API commandes/stocks : export, import Excel, synchronisation | 8000 (réseau `back`) | non routée publiquement | En attente de route Traefik |
| `e-commerce--worker-1` | Traitement des tâches (arq) | interne | — | En ligne |
| `e-commerce--watcher-1` | Surveillance du dossier Excel | interne | — | Arrêté (à redémarrer) |

Réseaux Docker : `ecommerce_back` (services internes), `proxy` (Traefik, externe).

## Déploiement

1. DNS `A` (DNS only) vers `191.45.1.107` pour `shop`, `admin`, `api`, `logistique` sur `senegalnature.com`.
2. Backend : `cd medusa-store && docker compose up -d`.
3. Boutique : `cd medusa-store && docker compose -f shop.compose.yaml up -d --force-recreate`.
4. Logistique : `cd logistique && docker compose up -d`.
5. API et worker : `docker compose up -d --build api worker watcher` (à la racine du projet).

## Vérifications (sans DNS)

```
curl -sk --resolve shop.senegalnature.com:443:127.0.0.1 https://shop.senegalnature.com/fr
curl -sk --resolve logistique.senegalnature.com:443:127.0.0.1 https://logistique.senegalnature.com/
curl -sk -o /dev/null -w '%{http_code}
' -H 'X-API-Key: VOTRE_CLE' http://127.0.0.1:8000/health
```

## Sécurité

- Les secrets (`.env`, `admin-credentials.txt`) et les dossiers `storefront/.env.local`, `node_modules`, `.medusa` sont exclus par `.gitignore`. Ne jamais les publier.
- Les routes de l'API (`/sync`, `/export`, `/import`, `/admin/dlq`) exigent l'en-tête `X-API-Key`.
- CORS : l'API n'accepte que l'origine `https://logistique.senegalnature.com`.
- La clé API ayant été affichée lors d'une vérification, elle doit être régénérée.

## À faire

- Router `api.senegalnature.com` vers l'API commandes dans Traefik (aujourd'hui Medusa y répond).
- Redémarrer le watcher.
- Protéger `logistique.senegalnature.com` par authentification administrateur.
- Harmoniser le style des pages produits, du pied de page et du menu.
- Authentification client (Better Auth) et interface logistique avancée.

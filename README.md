# WooCommerce / Excel Automation (prototype de préproduction)

Ce projet contient WordPress + WooCommerce (à installer depuis l'interface WordPress), MariaDB, FastAPI, PostgreSQL, Redis/arq, un worker, un watcher et Caddy.

## Démarrage sur Ubuntu avec Docker Compose

1. Copier `.env.example` vers `.env`.
2. Remplacer tous les secrets `REPLACE_ME` et les domaines ; `POSTGRES_PASSWORD` doit correspondre au mot de passe dans `DATABASE_URL` (encoder les caractères spéciaux dans l'URL).
3. Faire pointer les DNS vers le VPS ; ouvrir uniquement 80/443 au public.
4. `mkdir -p data/{inbox,export,archive,rejected} backups && sudo chown -R 1000:1000 data`
5. `docker compose config` puis `docker compose up -d --build`
6. Installer WooCommerce depuis l'administration WordPress, créer des clés REST et un webhook commandes vers `https://api.example.com/webhooks/woocommerce` avec le secret choisi.
7. Consulter `docker compose logs -f api worker watcher`.
8. Pour déclencher un export : `curl -X POST -H 'X-API-Key: VOTRE_CLE' https://api.example.com/sync/excel-export`.
9. Pour télécharger : `curl -H 'X-API-Key: VOTRE_CLE' -o commandes.xlsx https://api.example.com/export/commandes.xlsx`.
10. Déposer les fichiers modifiés dans `data/inbox` ou les envoyer avec `curl -X POST -H 'X-API-Key: VOTRE_CLE' -F 'file=@commandes.xlsx' https://api.example.com/import/excel`.

## Avertissements importants

**NE PAS exposer à des commandes réelles ou à des ventes actives sans audit et tests.** Ce livrable est une base technique non validée en environnement réel.

- Les mises à jour de stock sont **absolues** et peuvent écraser des ventes concurrentes. Désactiver `push_stock` tant qu'un mécanisme de contrôle de version / ajustements n'est pas implémenté.
- Les imports Excel n'ont pas encore de contrôle de version et peuvent réintroduire d'anciennes saisies.
- La clé `_tracking_number` doit être adaptée au plugin de suivi colis utilisé.
- Redis AOF ne garantit pas une livraison exactement une fois ; envisager un outbox PostgreSQL.
- `create_all` n'est pas une migration Alembic. Ajouter Alembic avant changement de schéma.
- L'API et les sauvegardes doivent être protégées ; secrets hors dépôt ; contrôler les permissions et les extensions WordPress.
- Épingler les images Docker par digest et les dépendances Python par versions testées avant mise en production.
- Le watcher dépend des notifications du système de fichiers ; le cron est un secours, pas une garantie de délai maximal.
- Prévoir des sauvegardes vérifiées et des tests de restauration, de charge, de webhooks et de reprise après panne.
- Ne pas activer plusieurs workers/exporteurs sans coordination renforcée.

## Vérification de syntaxe

`python -m compileall api/app`

## Répertoires

`data/export` : vue Excel ; `data/inbox` : imports ; `data/archive` : fichiers traités ; `data/rejected` : fichiers invalides.

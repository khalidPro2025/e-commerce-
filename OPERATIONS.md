# Exploitation et criteres d'acceptation

## Avant de lancer
- Ce paquet est une **release candidate**, pas une garantie de fonctionnement sur un VPS non teste.
- Les commandes de stock ne sont volontairement PAS poussees automatiquement. Une strategie transactionnelle cote WooCommerce est necessaire avant de les activer.
- Tester sur un site WooCommerce de staging avec donnees fictives.

## Demarrage
1. Copier `.env.example` vers `.env` et remplacer les secrets.
2. Configurer DNS des deux domaines sur l'adresse publique du VPS.
3. `mkdir -p data/{export,inbox,archive,rejected} backups`
4. `sudo chown -R 1000:1000 data`
5. `docker compose config`
6. `docker compose up -d --build`
7. `docker compose ps` puis `docker compose logs --tail=100 api worker watcher`
8. Installer WooCommerce depuis WordPress et creer les cles API / webhooks.

## Tests
- Syntaxe: `python -m compileall -q api/app`
- Tests unitaires: depuis `api`, installer les dependances puis `python -m unittest discover -s tests -v` avec variables de configuration de test.
- S'assurer que `/health` repond apres demarrage.
- Tester webhook HMAC, doublons, hors ordre, indisponibilite Redis, reprise worker, imports anciens, mauvais fichiers, permissions et restauration des sauvegardes.

## Sauvegarde
- Sauvegarder PostgreSQL, MariaDB, WordPress, les fichiers Excel et Redis hors du VPS.
- Verifier une restauration sur un environnement isole avant toute mise en service.

## Limites connues
- L'API de commandes et le stock Woo ne sont pas transactionnels entre eux.
- Une version Excel valide au moment de l'import ne garantit pas une mise a jour sans concurrence pendant le push.
- Pas de suite d'integration WooCommerce ni de test de charge fournis.
- Les versions des images et dependances doivent etre figees apres tests.
- Alembic, observabilite complete, reprise de DLQ, securite et politiques de retention restent a qualifier.

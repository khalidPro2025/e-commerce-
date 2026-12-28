# Checklist de mise en production (validation obligatoire)

Ce projet n'est PAS certifie production. Une execution syntaxique ne remplace pas les tests d'integration.

- [ ] DNS, HTTPS, pare-feu, acces SSH et certificats verifies.
- [ ] Secrets aleatoires, rotation, permissions, acces administrateur limites.
- [ ] Versions Docker et Python figees apres qualification; scan de dependances.
- [ ] Tests de bout en bout commandes, webhooks, doublons, hors ordre et pannes Redis.
- [ ] Tests de sauvegarde/restauration PostgreSQL, MariaDB, volumes WordPress et archives.
- [ ] Tester les imports simultanes et les fichiers obsoletes; gerer les erreurs partielles.
- [ ] Installer et valider les migrations Alembic avant evolution du schema.
- [ ] Mettre en place monitoring, alertes, rotation des logs, retention et procedure de reprise.
- [ ] Revoir la synchronisation du stock: la comparaison de revision Excel ne suffit pas a proteger une vente simultanee. Le push de stock est desactive dans le worker. Ne le reactiver qu'apres une vraie strategie transactionnelle et des tests.
- [ ] Confirmer la compatibilite de la cle de suivi colis avec le plugin WooCommerce.
- [ ] Valider les regles RGPD et la conservation des donnees personnelles.
- [ ] Tester le deploiement sur une instance de preproduction avec donnees fictives.

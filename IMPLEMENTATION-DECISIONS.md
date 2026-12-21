# Décisions d'implémentation (2026-12-20)

Décisions prises par l'utilisateur pour les blocs restants :

1. **SSO** : commencer par **OIDC**, puis SAML. Tests sans IdP externe
   (faux provider), vérification navigateur limitée sans IdP réel.
2. **Co-branding** : personnaliser le **logo des pages publiques**
   (vues/dashboards partagés) par workspace. Pas de branding global de
   l'instance pour l'instant.
3. **Fonctions IA** : utiliser **Ollama local** comme fournisseur pour les
   vérifications UI (aucune clé API nécessaire). Si Ollama n'est pas
   disponible sur la machine, les fonctions IA restent couvertes par les
   tests backend avec `test_generative_ai`.
4. **Switch « Afficher le logo »** : implémenter un **endpoint dédié** pour
   `show_logo` (contrôlé par la permission `database.table.view.update_public`),
   au lieu de passer par l'endpoint générique de mise à jour de vue
   (comportement upstream : champ refusé).

## Ordre d'exécution proposé

1. Endpoint dédié `show_logo` + branchement du switch (petit, vérifiable).
2. SSO OIDC (modèle de configuration par workspace, tests backend).
3. Co-branding : logo de workspace sur les pages publiques.
4. Kuma/MCP : en dernier (dépend d'Ollama et d'un travail d'assistant).

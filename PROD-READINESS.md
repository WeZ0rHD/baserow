# Validation production - fork Baserow OSS full (Kuma Lot 3 + durcissement)

Etat au 2026-12-26. Branche `oss-full`. Ce document recense ce qui a ete
verifie pour un usage production, les corrections apportees pendant cette
phase, les limites connues et les seules taches manuelles restantes.

## 1. Validations effectuees

### Backend
- `manage.py check` avec les settings production (`baserow.config.settings.base`,
  `DEBUG=False`, `SECRET_KEY` fort, `BASEROW_PUBLIC_URL` HTTPS) : **0 erreur**
  (`System check identified no issues`).
- `manage.py check --deploy` : **exit 0**, aucune erreur. Les seuls warnings
  restants sont : warnings `drf_spectacular` preexistants (dont ceux, corriges,
  du code Kuma) et 4 warnings `security.W004/W008/W012/W016` qui dependent de
  variables d'environnement de production (HSTS, redirection HTTPS, cookies
  securises derriere le reverse proxy Caddy de Baserow).
- **Base vierge** : creation d'une base PostgreSQL vide, `manage.py migrate`
  de zero -> **518 migrations appliquees, 284 tables**, extension `vector`
  presente, tables Kuma (`assistant_schedule`, `assistant_memory`,
  `assistant_document`, `assistant_documentchunk`, `assistant_usage`)
  creees. Base supprimee apres verification.
- `tests/baserow/core/assistant` : 46 tests verts.
- Roles RBAC API : 6 tests verts ; Data sync : 68 tests verts ; Webhooks :
  43 tests cibles verts (les tests upstream utilisant `mydomain.com`
  echouent dans ce conteneur uniquement parce que ce domaine ne resout pas
  dans le DNS local, validateur d'URL inchange) ; Ruff propre sur tous les
  fichiers touches.
- Celery worker + Celery beat reels (processus temporaires dans le conteneur
  backend) : la tache periodique `run_due_assistant_schedules` est decouverte
  par RedBeat et executee chaque minute ; une planification Kuma due a ete
  executee automatiquement par le worker (Ollama `qwen3:1.7b`), avec
  `last_status=success`, `last_result` rempli, `next_run_at` avance de
  l'intervalle et chat + messages persistes. La tache `run_due_data_syncs` est
  egalement enregistree et executee par le beat/worker.

### Frontend
- ESLint propre sur les fichiers modifies.
- Build production Nuxt (`APP_ENV=production nuxt build` dans une copie du
  dossier `web-frontend`) : compilation Vite client + SSR **reussie**
  (1789 modules transformes, `Server built in 59-70s`, `.output/public`
  genere). L'etape finale Nitro (`Building Nuxt Nitro server`) n'a pas pu
  etre menee a terme dans cet environnement : Docker Desktop/WSL s'est arrete
  pendant cette etape faute de memoire (limite d'environnement, le code Nitro
  n'est pas modifie par le fork). A relancer sur une machine avec plus de
  memoire allouee a Docker lors du build de l'image de production.
- Parcours navigateur (Chromium headless) realises :
  - Kuma Lots 1 a 3 : streaming, Markdown, selecteur de modele, journal
    d'actions, confirmation/refus/undo, Stop, regeneration, feedback, copie,
    onglets Planifications / Memoire & documents / Usage & export, execution
    d'une planification, import/suppression de document, exports telecharges.
  - Branding : configuration CSS/JS personnalise dans l'editeur, publication,
    page publique anonyme -> styles appliques et script execute ; application
    non publiee inaccessible anonymement.
  - Roles RBAC : creation de role, edition des permissions par badges,
    sauvegarde, persistance, assignation a un membre et effet reel sur les
    permissions ; erreurs de validation affichees dans l'UI (corrige) :
    nom en doublon -> "Un role porte deja ce nom.", permission inconnue ->
    "Une ou plusieurs permissions sont invalides...", alerte effacee apres
    correction (verifie dans Chromium).
  - Automations : trigger "commentaire de ligne cree" : creation d'une
    integration Baserow local depuis le panneau du noeud, selection de la
    base "Verify Autom DB" et de la table "Verify Comments Table", libelle du
    noeud mis a jour ("Un commentaire de ligne est cree dans Verify Comments
    Table"), configuration persistee cote API (`integration_id=7`,
    `table_id=11`), aucune erreur console ni requete en echec (verifie dans
    Chromium).
  - Webhooks : livraison HTTP reelle vers un recepteur local (en-tetes
    personnalises, methodes GET/POST, echec 500 -> retries puis webhook
    desactive, `TableWebhookCall` renseigne, requete rows non impactee),
    signature HMAC-SHA256 verifiee cote recepteur ; test-call signe et secret
    conserve sur PATCH partiel (tests API).

### Integrations
- Jira data sync : testee de bout en bout contre un mock HTTP distant
  (tunnel temporaire) : pagination, upsert/suppression, erreurs 401/500/JSON
  invalide. Fallback ajoute pour le nouvel endpoint Jira Cloud
  `/rest/api/3/search/jql` (l'ancien `/rest/api/3/search` renvoie HTTP 410).
- Data sync Baserow : creation de table synced et synchronisation validees
  (cle primaire `id`, types, pagination, upsert, suppression) ; blocage des
  adresses privees contournable via `BASEROW_INTEGRATIONS_ALLOW_PRIVATE_ADDRESS=true`.
  E2E reel apres corrections (processus avec
  `BASEROW_INTEGRATIONS_ALLOW_PRIVATE_ADDRESS=1`, API reelle
  `POST /api/database/data-sync/database/{id}/` -> 200, propriete `id`
  `unique_primary=true` du premier coup) : sync 1 = 2 lignes creees (Notes +
  date), puis mise a jour d'une ligne source + suppression + ajout -> sync 2
  reflete exactement les 3 changements (2 lignes finales), sync 3 sans
  changement OK ; le token n'apparait jamais dans les reponses API
  (`GET`/`POST`).
- GitHub / GitLab / HubSpot : enregistrement, creation de tables et gestion
  d'erreur d'authentification (401) verifiees avec de faux jetons ; une
  synchronisation reelle necessite de vrais comptes.

## 2. Bugs corriges pendant la validation production

1. `populate_check`/schema OpenAPI : `CreatedOnLastModifiedBaseFieldType`
   exposait `date_dependency_field_id`/`date_dependency_days` (absents des
   modeles `CreatedOnField`/`LastModifiedField`) -> exception
   `drf_spectacular.E001` qui faisait echouer le demarrage production.
2. Schema OpenAPI : `get_example_row_metadata_serializer()` renvoyait un
   serializer vide sans provider de metadonnees (mode OSS-only) -> crash
   `AttributeError` pendant la generation du schema. Fallback `DictField`.
3. Migration historique `0081_batch_webhooks` : importait les modeles vivants
   (`TableWebhook`), ce qui cassait toute installation neuve depuis l'ajout de
   `secret` -> remplace par `apps.get_model(...)`.
4. Roles RBAC : types invalides dans `permissions` -> HTTP 500 ; noms en
   doublon en PATCH -> HTTP 500 ; erreurs de validation silencieuses dans
   l'UI -> validation typee + reponses `ERROR_REQUEST_BODY_VALIDATION` +
   message inline dans l'UI.
5. Webhooks : tout PATCH sans `secret` effacait le secret stocke (UI
   envoyait `secret: ''`) -> seuls les champs soumis sont appliques et le
   formulaire n'envoie plus un secret vide ; le test-call ne signait pas le
   payload -> signature ajoutee.
6. Data sync Baserow : aucune propriete `unique_primary` (creation
   impossible) -> propriete `id` ajoutee ; `advocate` bloque les URLs privees
   sans respecter `INTEGRATIONS_ALLOW_PRIVATE_ADDRESS` -> utilisation du
   helper commun ; tokens exposes en clair par l'API GET -> `write_only` cote
   backend + edition protegee cote formulaires (mot de passe vide = inchange) ;
   comparaison de dates (churn a chaque sync) normalisee ; fallback Jira Cloud
   `search/jql`.
7. Kuma : `confirm_tool_call`/`undo_tool_call` hors transaction
   (`select_for_update` en erreur reelle) -> decorateur `transaction.atomic`.

## 3. Limites connues (non bloquantes, documentees)

- L'API de signature des webhooks signe le **JSON canonique** (cles triees,
  separateurs compacts) : les recepteurs doivent recalculer le HMAC sur
  `json.dumps(payload, sort_keys=True, separators=(",", ":"))`, pas sur le
  corps brut. Comportement conforme au helper affiche dans l'UI.
- Les fournisseurs cloud Kuma (OpenAI/Anthropic/Mistral/OpenRouter) sont
  valides par mocks/TestModel, pas avec de vraies cles.
- Les embeddings Kuma utilisent Ollama uniquement (`nomic-embed-text`).
- Kuma : pas de suppression destructive, plafonds 20 tables / 80 champs pour
  `create_database_schema`, pas de deduplication memoire, pas d'undo sur la
  suppression d'un document.
- Data sync GitHub/GitLab/HubSpot : URLs API figees, testees uniquement pour
  les erreurs d'authentification sans comptes reels.
- Le 403 GitHub (rate limit) est traite comme un jeton invalide.
- Le PATCH d'une data sync renvoie le serializer generique (sans les champs
  specifiques du type contrairement au GET).
- Le formulaire webhook n'affiche pas le secret stocke (seul `has_secret` est
  expose) ; retaper un secret dans l'edition le remplace.
- `check --deploy` conserve 4 warnings de securite lies aux variables d'env
  de production et des warnings drf_spectacular preexistants.
- 2 tests upstream lies au champ IA `ai_choice` echouent de facon preexistante
  (`test_get_row_serializer_with_user_field_names`,
  `test_serialize_group_by_metadata_on_all_fields_in_interesting_table`) :
  limite deja documentee dans `ROADMAP.md` (pas de sortie choice avec options
  de selection pour le champ IA).
- Tests webhooks upstream utilisant le domaine `mydomain.com` : echouent dans
  ce conteneur car ce domaine ne se resout pas dans le DNS local (validateur
  d'URL inchange) ; non lies aux modifications.

## 4. Taches manuelles restantes

1. **Deploiement production** : je n'ai ni serveur cible, ni domaine, ni
   secrets de production. A fournir/renseigner : hote + domaine + `SECRET_KEY`
   fort + `BASEROW_PUBLIC_URL` HTTPS + SMTP, puis lancer la stack prod
   (`docker-compose.yml` avec `web-frontend`, `celery`, `celery-beat-worker`,
   `caddy`) ; les planifications Kuma et data sync s'executeront alors
   automatiquement via Celery worker + beat.
2. **Cles providers IA cloud (optionnel)** : saisir OpenAI/Anthropic/Mistral/
   OpenRouter dans les reglages du workspace pour les activer ; sans cles,
   Ollama local fonctionne seul.
3. **Comptes externes reels (optionnel)** : identifiants Jira Cloud / GitHub
   / GitLab / HubSpot / fournisseur OIDC externe pour valider ces integrations
   avec de vrais comptes.

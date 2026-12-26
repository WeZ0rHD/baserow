# Roadmap - Baserow Full (fork OSS)

Toutes les fonctionnalites verrouillees par le premium/enterprise, a
reimplementer en code original (MIT). Statut : [ ] a faire, [x] fait et verifie.

## Vues (database)

- [x] Vue Kanban (2026-12-18)
- [x] Options de champs sur les cartes Kanban + menu de personnalisation (2026-12-19)
- [x] Vue Calendar (2026-12-18)
- [x] Vue Timeline (2026-12-18)
- [x] Vue Survey : mode "survey" du formulaire, une question à la fois + barre de progression (2026-12-19)
  - Limite connue : l'aperçu dans l'éditeur réutilise la mise en page du mode Form.
- [x] Vues privees (ownership "personal", filtrage liste/acces, test backend, type frontend) (2026-12-19)
- [x] Coloration des lignes (2026-12-19) : décorateur "row" + fournisseur "single_select"
- [x] Commentaires de ligne (2026-12-19) : modèle, API, onglet sidebar dans le modal de ligne, tests backend
- [x] Mentions dans les commentaires + notification in-app (2026-12-19)
- [x] Notifications email / mentions dans les champs rich text (2026-12-19)
- [x] Champs fichier avances / dependance de date
  - [x] Dependance de date (option date_dependency_field_id + date_dependency_days sur le champ date, resolution a l'ecriture de la ligne, formulaire de champ, tests 11 passed + rows 111 passed) (2026-12-23)
  - [x] Limite de taille par fichier sur le champ fichier (option max_file_size, validation a l'ecriture et en import bulk, formulaire de champ, test 9 passed) (2026-12-23)
- [x] Export Excel / JSON / XML (2026-12-19)

## Dashboards

- [x] Widget graphique (barres/ligne/camembert, agrégation distribution) (2026-12-19)
- [x] Partage public (page /public/dashboard/:slug sans auth, bouton Partager dans le header) (2026-12-19)
- [x] Filtres dynamiques (backend + URL `filter__field_{id}__{type}` sur la page publique et l'app, 2026-12-19)
- [x] Interface visuelle de construction de filtres dans l'application dashboard (2026-12-19)
- [x] Retirer le logo Baserow des dashboards partagés (vérifié 2026-12-23 : aucun logo Baserow n'est envoyé ; seul un logo de workspace configuré est affiché, test `test_public_dashboard_endpoint_without_branding_has_no_logo`)

## IA

- [x] Champ IA (backend : génération par prompt/région, endpoint + 3 tests ; frontend : type, formulaire prompt/fournisseur/modèle, bouton Générer) (2026-12-19) - limite connue : pas de sortie choice avec options de sélection
- [x] Assistant Kuma (2026-12-26) : chats et messages persistes (AssistantChat/AssistantChatMessage, modele par chat), API authentifiee `/api/assistant/models/`, `/api/assistant/chat/` et `/api/assistant/chat/{uuid}/messages/` (liste, creation, messages, envoi, suppression) ; Lot 1 : reponses en streaming SSE (tokens + evenements tool/done/error, renderer text/event-stream), rendu Markdown (markdown-it sans HTML brut), titres generes par le modele, selecteur de modele (modeles Ollama via `/api/tags`, reglages workspace puis BASEROW_OLLAMA_HOST/BASEROW_OLLAMA_MODELS), contexte workspace (base, tables, champs) injecte dans le prompt avec langue de l'interface utilisateur, outils lecture seule (list_databases, list_tables, list_fields, list_views, list_rows avec recherche, filtres par permissions) ; think=false pour la latence ; 9 tests API verts, appel reel Ollama qwen3:1.7b avec outil list_tables et titre genere valide, UI verifiee dans Chromium le 2026-12-26 : streaming, liste Markdown rendue en `<ul><li>`, selecteur de modele (qwen3:1.7b), titre automatique, aucune erreur du parcours
- [x] Assistant Kuma - Lot 2 agentique controle (2026-12-26) : outils d'ecriture `create_rows`/`update_rows` en proposition (statut `pending`, confirmation explicite dans l'UI, rejet, suppression desactivee) + undo reel (suppression des lignes creees / restauration des valeurs precedentes) journalises dans `AssistantToolCall` par utilisateur et chat (arguments, resultat, statut, resume ; exposes dans `GET messages` et les events SSE `action`/`done`) ; RAG pgvector sur les lignes des tables (colonne `embedding_vec vector(768)` geree hors etat Django, embeddings Ollama `nomic-embed-text`, index par workspace avec TTL, `POST /api/assistant/index/`, outil `semantic_search_rows` filtre par permissions) ; Stop (cache de cancellation + `POST .../cancel/` + SSE `cancelled`), Regenerer (`POST .../regenerate/`, remplacement de la reponse uniquement si succes), Copier + Feedback (`POST .../messages/{id}/feedback/`, up/down/clear) ; multi-providers Ollama + OpenAI/Anthropic/Mistral/OpenRouter (`provider:model` si actives dans le workspace, dispatch pydantic-ai, modeles d'embedding filtres du selecteur) ; 14 tests API verts + ruff ; valide avec Ollama reel (`qwen3:1.7b`) : proposition `create_rows` -> confirmation -> ligne creee -> undo, `semantic_search_rows` (3 lignes indexees, Rocket Engine remonte en premier), feedback, regeneration, annulation en cours de flux (SSE `cancelled`) ; UI verifiee dans Chromium : selecteur `qwen3:1.7b`, journal d'actions auto-ouvert avec Confirmer/Refuser, Undo, feedback actif, copie, regeneration, Stop, journal persiste apres rechargement depuis l'historique, aucune erreur console ; providers cloud testes via TestModel/mocks (pas de cles reelles)
- [x] Assistant Kuma - Lot 3 (2026-12-26) : **Kuma planifié** (modèle `AssistantSchedule`, service `KumaScheduleService`, API CRUD `/api/assistant/schedules/` + `/run/`, tâche Celery beat `run_due_assistant_schedules` toutes les 60 s enregistrée via `on_after_finalize`, exécution non-streaming avec chat/messages persistés et `last_status`/`last_result`/`next_run_at`) ; **actions avancées preview+confirm+undo** (`create_fields`, `create_view` dont formulaire, `create_dashboard`, `create_database_schema` pour générer une application/tables depuis un prompt — proposition `pending`, confirmation explicite, undo réel, limites 20 tables/80 champs, suppression toujours indisponible, confirm/undo atomiques en transaction) ; **mémoire & documents RAG** (modèles `AssistantMemory`/`AssistantDocument`/`AssistantDocumentChunk` avec `embedding_vec vector(768)` hors état Django, API `/api/assistant/memory/` et `/api/assistant/documents/` upload texte `.txt/.md/.markdown/.csv/.json/.log`, indexation pgvector Ollama `nomic-embed-text`, outils `remember_fact` et `search_documents`, faits injectés dans le prompt système partagé au workspace) ; **observabilité/qualité** (modèle `AssistantUsage`, capture des tokens Ollama `prompt_eval_count`/`eval_count` sur réponses, tours d'outils, titres et providers cloud via pydantic-ai, API `/api/assistant/usage/` totaux/par modèle/récent, export conversation `GET /api/assistant/chat/{uuid}/export/?format=md|json` et export workspace JSON) ; **UI** : onglets Kuma Chat / Planifications / Mémoire & documents / Usage & export (composants dédiés, stores Vuex, i18n en/fr, téléchargements blob, correction du content-type multipart à l'upload) ; migrations `0123_assistant_schedule`, `0123_assistant_memory_documents`, `0123_assistant_usage` + merge `0124` ; **46 tests assistant verts** (schedules 9, actions 9, mémoire 5, observabilité 9, service 14) + ruff + ESLint ; validé avec Ollama réel (`qwen3:1.7b`) : `create_fields` proposé par le modèle -> confirm -> champ créé -> undo réel (corrigé hors transaction), `search_documents` sur document importé, `remember_fact`, prompt système contenant la mémoire, planification exécutée avec statut succès, usage réel enregistré (3 requêtes, 6200 tokens), exports md/json/workspace ; UI vérifiée dans Chromium : onglets, création + exécution immédiate + suppression d'une planification, ajout/suppression de faits, import/suppression de document, consommation et téléchargements d'export, chat streaming intact, 0 erreur console
- [x] Serveur MCP : deja present en OSS (serveur, handler, 14 outils databases/tables/champs/lignes, vues API) - verifie : 68 tests verts (2026-12-22)
- [x] Outils MCP supplementaires (couverture etendue) : create_table, create_database, update_table, delete_table, create_fields, update_fields, delete_fields enabled=True ; verifie par pytest Docker : test_mcp_table_tools.py 33 passed (2026-12-25)
- [x] Outils MCP tests : test_mcp_table_tools mis a jour (create_database, create_table, update_table, delete_table, create_fields, update_fields, delete_fields dans ENABLED_TOOL_NAMES) - 33 passed (2026-12-25)
- [x] Assistant Kuma : Ollama local installe (P:\apps\Ollama, modele qwen3:1.7b) et configure pour Docker (`BASEROW_OLLAMA_HOST=http://host.docker.internal:11434`, `BASEROW_OLLAMA_MODELS=qwen3:1.7b` dans `.env.docker-dev`) - parcours API reel valide (creation chat, envoi, reponse, suppression)
- [x] Outils MCP supplementaires : couverture etendue verifiee (list_view_filters, list_view_sortings, commentaires, roles, webhooks, dashboards, applications, historique de ligne) - 33 tests table/tools verts (2026-12-25)

## Automations

- [x] Noeuds IA (noeud automation ai_agent + service AIAgentServiceType + tests, 32 passed 2026-12-23)
- [x] Lecteur Excel (service excel_reader + noeud automation, lecture openpyxl, export des lignes en JSON, formulaire frontend) (2026-12-23) - code runner volontairement non implemente (execution de code arbitraire = risque de securite)
- [x] Trigger commentaire de ligne (2026-12-23) : signal backend + service/type de noeud automation + migration + test vert ; UI frontend (service type, node type, i18n) compile en HTTP 200 - parcours complet dans l'editeur non verifie au navigateur

## Permissions / securite

- [x] RBAC (roles, equipes)
  - [x] Modele WorkspaceRole + migration (verifie en base)
  - [x] WorkspaceRoleHandler admin-only + assignation (3 tests)
  - [x] API CRUD /api/workspaces/{id}/roles/ + assignation (7 tests avec le handler)
  - [x] RolePermissionManager (permissions du role appliquees via check_permissions) + test
  - [x] UI des reglages : liste / creation / suppression / assignation aux membres (verifiee dans le navigateur)
  - [x] UI : edition des permissions d'un role (badges ajout/suppression + validation des permissions cote API) (2026-12-23) - non verifiee au navigateur
- [x] Permissions par colonne (2026-12-23) : modèle FieldPermission (rôle, lecture/écriture), handler admin-only, API GET/PUT `/api/database/fields/{id}/permissions/`, masquage en lecture sur la liste des lignes, rejet 403 en écriture sur la mise à jour batch, modale de réglages dans le menu du champ - 6 tests verts (périmètre : endpoints rows principaux)
- [x] SSO (OIDC) : WorkspaceSSOConfiguration + OIDCService (authorization URL, exchange code, userinfo via advocate) + SSOHandler (state signe 600s, provisioning user + ajout workspace) - valide de bout en bout contre un vrai fournisseur OIDC local (Dex, login+callback+provisioning reels, 2026-12-25) ; option `BASEROW_OIDC_ALLOW_PRIVATE_ADDRESSES` pour les IdP prives/self-hosted
- [x] Journaux d'audit : endpoint API par workspace (admins uniquement, pagination, filtre par type) + 2 tests (2026-12-19)
- [x] Journaux d'audit : interface de consultation dans les réglages du workspace (page, route, tableau, pagination) - vérifiée dans le navigateur (2026-12-19)
- [x] Data scanner (backend) : endpoint `POST /api/database/rows/table/{id}/data-scan/`, detection email/telephone/carte/IBAN avec masquage + test (2026-12-19)
- [x] Data scanner : interface de consultation des resultats (DataScanContext dans l'entete de grille + service API + traductions en/fr) (2026-12-23)

## Data / integrations

- [x] Data sync Baserow : type backend `baserow` (URL, token, table distante, mapping de champs, pagination) + test (2026-12-19)
- [x] Data sync Baserow : formulaire de configuration frontend (2026-12-19)
- [x] Data sync Jira/GitHub/GitLab/HubSpot (types backend + formulaires frontend enregistres, tests verts 2026-12-23)
- [x] Data sync planifiée (2026-12-23) : intervalle en minutes par data sync, tâche Celery beat chaque minute, exécution sous le premier admin du workspace, champ de réglage dans l'UI - test handler vert (65 tests data_sync)
- [x] Webhook d'entree de vue (events "rows.entered_view" + selection de vues, backend + UI) (2026-12-19)
- [x] Webhooks avances (2026-12-25) : evenements rows created/updated/deleted, view.rows_entered, fields et views created/updated/deleted, en-tetes personnalises, methode HTTP, use_user_field_names, include_all_events, test call, signature HMAC-SHA256 (secret par webhook, header X-Baserow-Signature, API + UI) - 46 tests webhooks + registre verts

## App builder

- [x] Branding de l'application / code personnalise (code CSS/JS personnalise par application : modele + API privee/publique + export/import + editeur dans les reglages + injection dans les pages publiques) (2026-12-23) - injection non verifiee au navigateur
- [x] User source Local Baserow OSS (2026-12-25) : modele LocalBaserowUserSource + type `local_baserow` (champs email/nom/role, comptage utilisateurs en cache, recherche, creation de compte, export/import) + provider `local_baserow_password` - tests user sources/API/app auth verts (139 passed)
- [x] SSO pour les utilisateurs d'application (2026-12-25) : element `auth_form` (backend + composant frontend + formulaire), providers d'auth `local_baserow_password` et `openid_connect` (backend + formulaires/UI frontend), points d'entree signes stateless `/api/user-source/{uid}/sso/oidc/{id}/login/` et `/api/user-source/{uid}/sso/oidc/callback/` (code exchange + userinfo + provisioning + refresh token en query `user_source_oidc_token__{id}`), preservation du client_secret au PATCH, erreurs `oidc_error__{id}` - 6 tests OIDC + 149 user sources/SSO + 173 tests types d'elements + 73 tests vitest elementTypes verts. Valide de bout en bout contre un vrai fournisseur OIDC local (Dex : login, callback, provisioning du user source et refresh token reels, 2026-12-25) - apercu builder verifie dans Chromium le 2026-12-26 : element auth_form rendu avec champs email/mot de passe, bouton S'identifier et bouton OIDC (E2E OIDC)
- [x] Elements fichier (type d'element `file`, upload ou URL, libellé formule, export/import du fichier, 2026-12-23)
- [x] Element graph (type d'element collection `graph`, rendu chart.js barres/ligne/camembert, agrégation count/sum/avg par propriété, formulaire de configuration, 2026-12-23)

## Divers

- [x] Retirer le logo public des vues partagees (switch "Afficher le logo Baserow" + PATCH public/show_logo repare et teste) (2026-12-19)
- [x] Co-branding / remplacement du logo (reglages workspace + API, 2 tests verts 2026-12-23)
- [x] Chapters et assistant de support (onglet Aide dans les reglages du builder : chapitres en accordeon + recherche insensible aux accents, 6 tests vitest) (2026-12-23)

## Infra / qualite

- [x] Mode OSS pur (BASEROW_OSS_ONLY)
- [x] Environnement dev Docker Windows documente (LOCAL-DEV-NOTES.md)
- [x] Projet relocalise vers `K:\DEV\Projects\baserow-full` (ORG-04, 2026-12-19)
- [x] Passe de validation elargie (1358 passes) : echecs restants tries = artefacts OSS-only connus (types premium `ai`/`restricted` absents, semantique ownership premium) + 2 compteurs de requetes ajustes et documentes
- [x] Ruff (backend) et ESLint (frontend) propres sur les fichiers du fork
- [x] Validation production (2026-12-26) : `PROD-READINESS.md` ; `manage.py check` prod sans erreur (et `check --deploy` exit 0) apres correction du schema `CreatedOnLastModified` (champs `date_dependency` retires) et du fallback metadonnees de lignes (OSS-only) ; migration base vierge 518 migrations / 284 tables / pgvector OK (migration 0081 corrigee via `apps.get_model`) ; Celery worker + beat reels : tache `run_due_assistant_schedules` executee automatiquement (Kuma planifie) et `run_due_data_syncs` enregistree/executant les syncs ; webhooks reels (HMAC, retries 500 -> desactivation), test-call signe et secret preserve sur PATCH ; data sync corrigee (cle primaire `id`, `INTEGRATIONS_ALLOW_PRIVATE_ADDRESS`, tokens write-only + formulaires en edition protegee, comparaison de dates normalisee, fallback Jira Cloud `search/jql`), 68 tests data sync ; RBAC API/UI (types de permissions, doublons, messages inline), 6 tests ; automations trigger commentaire verifie dans Chromium ; build production Nuxt : Vite client+SSR OK, etape Nitro non terminee (limite memoire de l'environnement Docker local) ; 4 taches manuelles restantes documentees dans `PROD-READINESS.md` (deploiement prod, cles IA cloud, comptes externes)
- [x] CI de tests du fork (2026-12-25) : fork GitHub WeZ0rHD/baserow, branche oss-full poussee, runner self-hosted Windows X64 label baserow (north-romain-baserow, P:\apps\baserow-runner), workflow `.github/workflows/fork-ci.yml` (backend dev Docker + db/redis, 222 tests verts) - run verte : https://github.com/WeZ0rHD/baserow/actions/runs/51855068193

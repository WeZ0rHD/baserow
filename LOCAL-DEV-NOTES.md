# Baserow Full (fork OSS) - notes de dev locales

Objectif : instance Baserow **sans module premium/enterprise**, avec les
fonctionnalites manquantes (kanban, calendar, timeline, survey, dashboards, ...)
reimplementees en code original sous licence MIT. Le code premium n'est jamais
copie ni contourne.

## Emplacement

- Sources : `K:\DEV\Projects\baserow-full` (fork de baserow/baserow, tag 2.2.2).
  Dossier maître unique (ORG-04) ; l'ancien emplacement `P:\Workspaces\baserow-full`
  a été déplacé et supprimé après vérification.
- Instructions du projet : ce fichier + `AGENTS.md` de Baserow.

## Configuration Windows (hors depot)

- `.env.docker-dev` (copie de `.env.docker-dev.example`) contient en plus :
  - `UID=1000` / `GID=1000` (requis par les cache mounts BuildKit sur Windows)
  - `BASEROW_OSS_ONLY=yes` (n'installe ni premium ni enterprise)
  - ports hote remappes car deja pris par d'autres projets :
    `WEB_FRONTEND_HOST_PORT=13000`, `BACKEND_HOST_PORT=18000`,
    `WEB_FRONTEND_PORT=14000` (Caddy media), `POSTGRES_PORT=15432`,
    `DEBUG_REDIS_PORT=16379`
- `backend/.env.testing-oss` : `(BASEROW_OSS_ONLY=1)`.
  La config de test Baserow ignore les variables d'environnement reelles sauf
  liste blanche ; `TEST_ENV_FILE` est le seul canal pris en compte.

## Demarrage

```powershell
docker compose --env-file .env.docker-dev -f docker-compose.yml -f docker-compose.dev.yml up -d db redis backend web-frontend
```

- Frontend : http://localhost:13000
- API : http://localhost:18000

## Pieges connus

- **HMR frontend inactif via bind mount Windows** : redemarrer `web-frontend`
  apres modification des sources. (Amelioration possible : activer le polling
  du watcher Vite.)
- **Backend** : apres un changement de type de vue / enregistrement de
  registre, redemarrer `backend` (le reload auto ne recharge pas toujours
  les registries et le process garde l'ancien code en memoire).
- `web-frontend/i18n/locales` est un symlink git, materialise en fichier texte
  par le checkout Windows. `langDir` pointe donc sur `../locales` dans
  `web-frontend/config/nuxt.config.base.ts`.
- `makemigrations --check` signale une derive preexistante upstream sur
  `formview.mode` (migration 0211 non generee volontairement pour ne pas
  casser les merges upstream).

## Tests backend

```powershell
docker compose --env-file .env.docker-dev -f docker-compose.yml -f docker-compose.dev.yml exec -T backend bash -c "cd /baserow/backend && TEST_ENV_FILE=.env.testing-oss pytest tests/baserow/contrib/database/view/test_kanban_view_type.py -x -q"
```

## Notre code (premier increment : vue Kanban)

- Backend : `views/models.py` (`KanbanView`, `KanbanViewFieldOptions`),
  `views/view_types.py` (`KanbanViewType`),
  `api/views/kanban/` (endpoint de listing),
  migrations `0209` + `0210`.
- Frontend : `modules/database/viewTypes.js` (`KanbanViewType`),
  `store/view/kanban.js`, `services/view/kanban.js`,
  `components/view/kanban/KanbanView.vue`,
  `modules/core/assets/scss/components/views/kanban.scss`.

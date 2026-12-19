# RBAC - roles personnalises par workspace (plan d'implementation)

Statut : concu, pas encore implemente.

## Modele (backend, app `core`)

```
WorkspaceRole
  workspace       FK -> Workspace (CASCADE)
  name            CharField(255)
  permissions     JSONField (liste d'operation types, ex. ["database.table.read"])
  order           SmallIntegerField (defaut 32767)
  created_by      FK -> User (SET_NULL)
  unique_together (workspace, name)
```

Optionnel v2 : `WorkspaceRoleAssignment(workspace_role, user)` ou extension de
`WorkspaceUser` avec `role FK -> WorkspaceRole`.

## Permission manager

- Nouveau `RolePermissionManager` enregistre dans `permission_manager_type_registry`.
- `get_permissions(user, workspace, context)` : union des permissions du role
  assigne + permissions de base du membre.
- En OSS-only, `PERMISSION_MANAGERS` ne contient pas `role` (retire sans
  enterprise) : enregistrer notre manager depuis l'app `core` en mode OSS.

## API (namespace `api.workspaces`)

- `GET    /api/workspaces/{workspace_id}/roles/`
- `POST   /api/workspaces/{workspace_id}/roles/`  {name, permissions}
- `PATCH  /api/workspaces/{workspace_id}/roles/{role_id}/`
- `DELETE /api/workspaces/{workspace_id}/roles/{role_id}/`
- `PATCH  /api/workspaces/{workspace_id}/members/{user_id}/`  {role_id}
- Permission : admins du workspace uniquement (meme controle que les audit
  logs : `WorkspaceUser.permissions == "ADMIN"`).

## Tests backend dedies

- creation/liste/mise a jour/suppression d'un role par un admin (200)
- refus pour un membre non admin (403)
- unicite du nom par workspace (400)
- validation : seules les operation types connues sont acceptees
- assignation d'un role a un membre puis verification que
  `CoreHandler().check_permissions` autorise/refuse selon le role

## UI (workspace settings)

- Nouvelle page `workspaceSettingsPage` type `roles`
  (`/workspace/:id/settings/roles`) : liste des roles, creation/edition
  (nom + permissions en cases a cocher groupees par ressource), suppression.
- Membre -> assignation de role dans la page Membres.

## Verification

1. `pytest tests/baserow/core/test_workspace_roles.py -q`
2. navigateur : creer un role, l'assigner, verifier l'acces.

import { Registerable } from '@baserow/modules/core/registry'

export class WorkspaceSettingsPageType extends Registerable {
  /**
   * The name of the page in the tabs navigation at the top of the page.
   */
  getName() {
    return null
  }

  constructor(...args) {
    super(...args)
    this.type = this.getType()

    if (this.type === null) {
      throw new Error('The type name of a workspace settings page must be set.')
    }
  }

  serialize() {
    return {
      type: this.type,
      name: this.getName(),
    }
  }

  /**
   * Responsible for returning whether the user has access
   * to this workspace settings page type. By default, they do.
   */
  hasPermission(workspace) {
    return true
  }

  /**
   * Responsible for returning whether the user has access to
   * this page's features in this workspace.
   */
  isFeatureActive(workspace) {
    return true
  }

  getFeatureDeactivatedModal(workspace) {
    return null
  }

  getRoute() {
    throw new Error('The `getRoute` method must be set.')
  }
}

export class MembersWorkspaceSettingsPageType extends WorkspaceSettingsPageType {
  static getType() {
    return 'members'
  }

  getName() {
    const { $i18n: i18n } = this.app
    return i18n.t('membersSettings.membersTabTitle')
  }

  getRoute(workspace) {
    return {
      name: 'settings-members',
      params: {
        workspaceId: workspace.id,
      },
    }
  }
}

export class InvitesWorkspaceSettingsPageType extends WorkspaceSettingsPageType {
  static getType() {
    return 'invites'
  }

  getName() {
    const { $i18n: i18n } = this.app
    return i18n.t('membersSettings.invitesTabTitle')
  }

  /**
   * Responsible for returning whether the user has access to the
   * invitations table by checking their `workspace.list_invitations` permission.
   */
  hasPermission(workspace) {
    return this.app.$hasPermission(
      'workspace.list_invitations',
      workspace,
      workspace.id
    )
  }

  getRoute(workspace) {
    return {
      name: 'settings-invites',
      params: {
        workspaceId: workspace.id,
      },
    }
  }
}

export class AuditLogsWorkspaceSettingsPageType extends WorkspaceSettingsPageType {
  static getType() {
    return 'audit-logs'
  }

  getName() {
    const { $i18n: i18n } = this.app
    return i18n.t('workspaceSettingType.auditLogs')
  }

  getRoute(workspace) {
    return {
      name: 'settings-audit-logs',
      params: {
        workspaceId: workspace.id,
      },
    }
  }
}

export class RolesWorkspaceSettingsPageType extends WorkspaceSettingsPageType {
  static getType() {
    return 'roles'
  }

  getName() {
    const { $i18n: i18n } = this.app
    return i18n.t('workspaceSettingType.roles')
  }

  getRoute(workspace) {
    return {
      name: 'settings-roles',
      params: {
        workspaceId: workspace.id,
      },
    }
  }
}

export class SSOWorkspaceSettingsPageType extends WorkspaceSettingsPageType {
  static getType() {
    return 'sso'
  }

  getName() {
    const { $i18n: i18n } = this.app
    return i18n.t('workspaceSettingType.sso')
  }

  getRoute(workspace) {
    return {
      name: 'settings-sso',
      params: {
        workspaceId: workspace.id,
      },
    }
  }
}

export class BrandingWorkspaceSettingsPageType extends WorkspaceSettingsPageType {
  static getType() {
    return 'branding'
  }

  getName() {
    const { $i18n: i18n } = this.app
    return i18n.t('workspaceSettingType.branding')
  }

  getRoute(workspace) {
    return {
      name: 'settings-branding',
      params: {
        workspaceId: workspace.id,
      },
    }
  }
}

export class McpToolsWorkspaceSettingsPageType extends WorkspaceSettingsPageType {
  static getType() {
    return 'mcp'
  }

  getName() {
    const { $i18n: i18n } = this.app
    return i18n.t('workspaceSettingType.mcp')
  }

  getRoute(workspace) {
    return { name: 'settings-mcp', params: { workspaceId: workspace.id } }
  }
}

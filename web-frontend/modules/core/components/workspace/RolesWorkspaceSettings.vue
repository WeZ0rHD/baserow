<template>
  <div class="workspace-roles">
    <h2 class="workspace-roles__title">{{ $t('workspaceRoles.title') }}</h2>
    <p class="workspace-roles__description">
      {{ $t('workspaceRoles.description') }}
    </p>
    <Alert v-if="errorMessage" type="error" class="margin-bottom-2">
      {{ errorMessage }}
    </Alert>
    <div class="workspace-roles__create margin-bottom-2">
      <FormInput
        v-model="newRoleName"
        :placeholder="$t('workspaceRoles.namePlaceholder')"
        class="margin-right-1"
        @keydown.enter.prevent="createRole"
      />
      <Button
        type="primary"
        :disabled="newRoleName.trim() === '' || creating"
        @click="createRole"
      >
        {{ $t('workspaceRoles.create') }}
      </Button>
    </div>
    <table v-if="roles.length" class="workspace-roles__table">
      <thead>
        <tr>
          <th>{{ $t('workspaceRoles.name') }}</th>
          <th>{{ $t('workspaceRoles.permissions') }}</th>
          <th></th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="role in roles" :key="role.id">
          <td>{{ role.name }}</td>
          <td>
            <template v-if="editingRoleId === role.id">
              <div class="workspace-roles__permissions margin-bottom-1">
                <span
                  v-for="permission in editingPermissions"
                  :key="permission"
                  class="workspace-roles__permission"
                >
                  {{ permission }}
                  <a
                    class="workspace-roles__permission-remove"
                    @click="removePermission(permission)"
                  >
                    <i class="iconoir-cancel"></i>
                  </a>
                </span>
              </div>
              <FormInput
                v-model="newPermission"
                :placeholder="$t('workspaceRoles.permissionsPlaceholder')"
                @keydown.enter.prevent="addPermission"
              />
            </template>
            <template v-else>
              {{ (role.permissions || []).join(', ') || '-' }}
            </template>
          </td>
          <td class="workspace-roles__assign">
            <Dropdown
              :placeholder="$t('workspaceRoles.assignTo')"
              class="dropdown--tiny"
              @input="assignRole(role, $event)"
            >
              <DropdownItem
                v-for="member in workspaceMembers"
                :key="member.id"
                :name="member.name"
                :value="member.id"
              ></DropdownItem>
            </Dropdown>
          </td>
          <td class="workspace-roles__actions">
            <a
              v-if="editingRoleId === role.id"
              :title="$t('workspaceRoles.save')"
              @click="saveRole(role)"
            >
              <i class="iconoir-check"></i>
            </a>
            <a
              v-else
              :title="$t('workspaceRoles.editPermissions')"
              @click="startEditing(role)"
            >
              <i class="iconoir-edit-pencil"></i>
            </a>
            <a :title="$t('workspaceRoles.delete')" @click="deleteRole(role)">
              <i class="iconoir-bin"></i>
            </a>
          </td>
        </tr>
      </tbody>
    </table>
    <div v-else class="workspace-roles__empty">
      {{ $t('workspaceRoles.empty') }}
    </div>
  </div>
</template>

<script>
import WorkspaceRoleService from '@baserow/modules/core/services/workspaceRoles'
import { notifyIf } from '@baserow/modules/core/utils/error'

export default {
  name: 'RolesWorkspaceSettings',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      roles: [],
      newRoleName: '',
      errorMessage: '',
      creating: false,
      editingRoleId: null,
      editingPermissions: [],
      newPermission: '',
    }
  },
  computed: {
    workspaceMembers() {
      if (!this.workspace.users) {
        return []
      }
      return this.workspace.users.map((member) => ({
        id: member.user_id,
        name: member.name,
      }))
    },
  },
  async mounted() {
    await this.fetchRoles()
  },
  methods: {
    clearError() {
      this.errorMessage = ''
    },
    handleError(error) {
      if (error.handler?.hasRequestBodyValidationError?.()) {
        const detail = error.handler.response?.data?.detail
        if (detail && typeof detail === 'object' && detail.name) {
          this.errorMessage = this.$t('workspaceRoles.errorDuplicateName')
        } else if (detail && typeof detail === 'object' && detail.permissions) {
          this.errorMessage = this.$t('workspaceRoles.errorInvalidPermissions')
        } else {
          this.errorMessage = this.$t('workspaceRoles.errorGeneric')
        }
        return
      }
      notifyIf(error, 'workspace')
    },
    async fetchRoles() {
      this.clearError()
      try {
        const { data } = await WorkspaceRoleService(this.$client).fetchAll(
          this.workspace.id
        )
        this.roles = data
      } catch (error) {
        this.handleError(error)
      }
    },
    async createRole() {
      const name = this.newRoleName.trim()
      if (name === '' || this.creating) {
        return
      }
      this.creating = true
      this.clearError()
      try {
        const { data } = await WorkspaceRoleService(this.$client).create(
          this.workspace.id,
          { name, permissions: [] }
        )
        this.roles.push(data)
        this.newRoleName = ''
      } catch (error) {
        this.handleError(error)
      } finally {
        this.creating = false
      }
    },
    async deleteRole(role) {
      this.clearError()
      try {
        await WorkspaceRoleService(this.$client).delete(
          this.workspace.id,
          role.id
        )
        this.roles = this.roles.filter((item) => item.id !== role.id)
      } catch (error) {
        this.handleError(error)
      }
    },
    async assignRole(role, userId) {
      this.clearError()
      try {
        await WorkspaceRoleService(this.$client).assign(
          this.workspace.id,
          role.id,
          userId
        )
      } catch (error) {
        this.handleError(error)
      }
    },
    startEditing(role) {
      this.editingRoleId = role.id
      this.editingPermissions = [...(role.permissions || [])]
      this.newPermission = ''
    },
    addPermission() {
      const permission = this.newPermission.trim()
      if (permission === '' || this.editingPermissions.includes(permission)) {
        return
      }
      this.editingPermissions.push(permission)
      this.newPermission = ''
    },
    removePermission(permission) {
      this.editingPermissions = this.editingPermissions.filter(
        (item) => item !== permission
      )
    },
    async saveRole(role) {
      const permissions = this.editingPermissions
      this.clearError()
      try {
        const { data } = await WorkspaceRoleService(this.$client).update(
          this.workspace.id,
          role.id,
          { permissions }
        )
        const index = this.roles.findIndex((item) => item.id === role.id)
        if (index !== -1) {
          this.roles.splice(index, 1, data)
        }
        this.editingRoleId = null
        this.editingPermissions = []
        this.newPermission = ''
      } catch (error) {
        this.handleError(error)
      }
    },
  },
}
</script>

<style scoped>
.workspace-roles__permissions {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.workspace-roles__permission {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border: 1px solid var(--palette-neutral-light);
  border-radius: 12px;
  font-size: 12px;
}

.workspace-roles__permission-remove {
  cursor: pointer;
}
</style>

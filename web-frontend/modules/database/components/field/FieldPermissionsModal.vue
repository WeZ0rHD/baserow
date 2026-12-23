<template>
  <Modal ref="modal" :title="$t('fieldPermissionsModal.title')">
    <div v-if="loading" class="loading"></div>
    <template v-else>
      <p class="margin-bottom-2">
        {{
          $t('fieldPermissionsModal.description', { fieldName: field.name })
        }}
      </p>
      <FormGroup
        v-for="role in roles"
        :key="role.id"
        small-label
        class="margin-bottom-2"
      >
        <template #label>{{ role.name }}</template>
        <Checkbox v-model="permissions[role.id].can_read" small>
          {{ $t('fieldPermissionsModal.canRead') }}
        </Checkbox>
        <Checkbox v-model="permissions[role.id].can_update" small>
          {{ $t('fieldPermissionsModal.canUpdate') }}
        </Checkbox>
      </FormGroup>
      <p v-if="roles.length === 0" class="margin-bottom-2">
        {{ $t('fieldPermissionsModal.noRoles') }}
      </p>
      <Error :error="error"></Error>
      <div class="align-right margin-top-2">
        <Button type="secondary" @click="hide">
          {{ $t('action.cancel') }}
        </Button>
        <Button type="primary" :loading="saving" @click="save">
          {{ $t('action.save') }}
        </Button>
      </div>
    </template>
  </Modal>
</template>

<script>
import modal from '@baserow/modules/core/mixins/modal'
import error from '@baserow/modules/core/mixins/error'
import FieldService from '@baserow/modules/database/services/field'
import WorkspaceRolesService from '@baserow/modules/core/services/workspaceRoles'

export default {
  name: 'FieldPermissionsModal',
  mixins: [modal, error],
  props: {
    field: {
      type: Object,
      required: true,
    },
    database: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      loading: false,
      saving: false,
      roles: [],
      permissions: {},
    }
  },
  methods: {
    show() {
      this.$refs.modal.show()
      this.fetch()
    },
    async fetch() {
      this.loading = true
      this.hideError()
      try {
        const [{ data: roles }, { data: permissions }] = await Promise.all([
          WorkspaceRolesService(this.$client).fetchAll(
            this.database.workspace.id
          ),
          FieldService(this.$client).getPermissions(this.field.id),
        ])
        this.roles = roles
        const map = {}
        roles.forEach((role) => {
          const existing = permissions.find((p) => p.role_id === role.id)
          map[role.id] = {
            can_read: existing ? existing.can_read : true,
            can_update: existing ? existing.can_update : true,
          }
        })
        this.permissions = map
      } catch (e) {
        this.handleError(e)
      }
      this.loading = false
    },
    async save() {
      this.saving = true
      this.hideError()
      try {
        const payload = Object.entries(this.permissions).map(
          ([roleId, permission]) => ({
            role_id: parseInt(roleId, 10),
            can_read: permission.can_read,
            can_update: permission.can_update,
          })
        )
        await FieldService(this.$client).setPermissions(this.field.id, payload)
        this.hide()
      } catch (e) {
        this.handleError(e)
      }
      this.saving = false
    },
  },
}
</script>

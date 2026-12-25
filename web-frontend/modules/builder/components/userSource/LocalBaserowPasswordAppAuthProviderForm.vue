<template>
  <form>
    <FormGroup
      :label="$t('localBaserowPasswordAppAuthProviderForm.passwordFieldLabel')"
      small-label
      required
    >
      <Dropdown
        v-model="values.password_field_id"
        fixed-items
        :disabled="!selectedTable || fieldsLoading"
        :placeholder="
          $t('localBaserowPasswordAppAuthProviderForm.passwordFieldLabel')
        "
      >
        <DropdownItem
          v-for="field in passwordFields"
          :key="field.id"
          :name="field.name"
          :value="field.id"
        />
        <template #emptyState>
          {{ $t('localBaserowPasswordAppAuthProviderForm.noFields') }}
        </template>
      </Dropdown>
    </FormGroup>
  </form>
</template>

<script>
import authProviderForm from '@baserow/modules/core/mixins/authProviderForm'
import tableFields from '@baserow/modules/database/mixins/tableFields'

export default {
  name: 'LocalBaserowPasswordAppAuthProviderForm',
  mixins: [authProviderForm, tableFields],
  props: {
    integration: {
      type: Object,
      required: true,
    },
    userSource: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      values: {
        password_field_id: null,
      },
      allowedValues: ['password_field_id'],
    }
  },
  computed: {
    databases() {
      return this.integration.context_data?.databases || []
    },
    selectedTable() {
      return this.databases
        .flatMap((database) => database.tables)
        .find(({ id }) => id === this.userSource.table_id)
    },
    passwordFields() {
      return this.tableFields.filter(({ type }) =>
        this.authProviderType.allowedPasswordFieldTypes.includes(type)
      )
    },
  },
  watch: {
    'userSource.table_id'(newTableId, oldTableId) {
      if (oldTableId !== undefined && newTableId !== oldTableId) {
        this.values.password_field_id = null
      }
    },
  },
  methods: {
    getTableId() {
      return this.userSource.table_id
    },
  },
}
</script>

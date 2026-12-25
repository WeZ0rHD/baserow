<template>
  <form>
    <LocalBaserowTableSelector
      v-model="computedTableId"
      :service-type="userSourceType"
      :databases="databases"
      :display-view-dropdown="false"
      dropdown-size="large"
    />

    <p>{{ $t('localBaserowUserSourceForm.description') }}</p>
    <FormRow class="margin-bottom-2">
      <FormGroup
        :label="$t('localBaserowUserSourceForm.emailFieldLabel')"
        small-label
        required
      >
        <Dropdown
          v-model="values.email_field_id"
          fixed-items
          :disabled="!selectedTable || fieldsLoading"
          :placeholder="$t('localBaserowUserSourceForm.emailFieldPlaceholder')"
          size="large"
        >
          <DropdownItem
            v-for="field in emailFields"
            :key="field.id"
            :name="field.name"
            :value="field.id"
          />
          <template #emptyState>
            {{ $t('localBaserowUserSourceForm.noFields') }}
          </template>
        </Dropdown>
      </FormGroup>

      <FormGroup
        :label="$t('localBaserowUserSourceForm.nameFieldLabel')"
        small-label
        required
      >
        <Dropdown
          v-model="values.name_field_id"
          fixed-items
          :disabled="!selectedTable || fieldsLoading"
          :placeholder="$t('localBaserowUserSourceForm.nameFieldPlaceholder')"
          size="large"
        >
          <DropdownItem
            v-for="field in nameFields"
            :key="field.id"
            :name="field.name"
            :value="field.id"
          />
          <template #emptyState>
            {{ $t('localBaserowUserSourceForm.noFields') }}
          </template>
        </Dropdown>
      </FormGroup>

      <FormGroup
        :label="$t('localBaserowUserSourceForm.roleFieldLabel')"
        small-label
      >
        <Dropdown
          v-model="values.role_field_id"
          fixed-items
          :disabled="!selectedTable || fieldsLoading"
          :placeholder="$t('localBaserowUserSourceForm.roleFieldPlaceholder')"
          size="large"
        >
          <DropdownItem
            :name="$t('localBaserowUserSourceForm.defaultRole')"
            :value="null"
          />
          <DropdownItem
            v-for="field in roleFields"
            :key="field.id"
            :name="field.name"
            :value="field.id"
          />
          <template #emptyState>
            {{ $t('localBaserowUserSourceForm.noFields') }}
          </template>
        </Dropdown>
      </FormGroup>
    </FormRow>
  </form>
</template>

<script>
import form from '@baserow/modules/core/mixins/form'
import tableFields from '@baserow/modules/database/mixins/tableFields'
import LocalBaserowTableSelector from '@baserow/modules/integrations/localBaserow/components/services/LocalBaserowTableSelector'

export default {
  name: 'LocalBaserowUserSourceForm',
  components: { LocalBaserowTableSelector },
  mixins: [form, tableFields],
  props: {
    application: {
      type: Object,
      required: true,
    },
    integration: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      values: {
        table_id: null,
        email_field_id: null,
        name_field_id: null,
        role_field_id: null,
      },
      allowedValues: [
        'table_id',
        'email_field_id',
        'name_field_id',
        'role_field_id',
      ],
    }
  },
  computed: {
    userSourceType() {
      return this.$registry.get('userSource', 'local_baserow')
    },
    databases() {
      return this.integration.context_data?.databases || []
    },
    computedTableId: {
      get() {
        return this.values.table_id
      },
      set(value) {
        this.values.table_id = value
      },
    },
    selectedTable() {
      return this.databases
        .flatMap((database) => database.tables)
        .find(({ id }) => id === this.values.table_id)
    },
    emailFields() {
      return this.tableFields.filter(({ type }) =>
        this.userSourceType.allowedEmailFieldTypes.includes(type)
      )
    },
    nameFields() {
      return this.tableFields.filter(({ type }) =>
        this.userSourceType.allowedNameFieldTypes.includes(type)
      )
    },
    roleFields() {
      return this.tableFields.filter(({ type }) =>
        this.userSourceType.allowedRoleFieldTypes.includes(type)
      )
    },
  },
  watch: {
    'values.table_id'(newValue, oldValue) {
      if (oldValue !== undefined && newValue !== oldValue) {
        this.values.email_field_id = null
        this.values.name_field_id = null
        this.values.role_field_id = null
      }
    },
  },
  methods: {
    getTableId() {
      return this.values.table_id
    },
  },
}
</script>

<template>
  <FormGroup
    small-label
    :label="$t('singleSelectValueProviderForm.field')"
    required
    class="margin-bottom-2 margin-top-1"
  >
    <Dropdown v-model="fieldId" :disabled="readOnly">
      <DropdownItem
        v-for="field in singleSelectFields"
        :key="field.id"
        :name="field.name"
        :value="field.id"
      ></DropdownItem>
    </Dropdown>
  </FormGroup>
</template>

<script>
export default {
  name: 'SingleSelectValueProviderForm',
  props: {
    view: {
      type: Object,
      required: true,
    },
    table: {
      type: Object,
      required: true,
    },
    database: {
      type: Object,
      required: true,
    },
    fields: {
      type: Array,
      required: true,
    },
    readOnly: {
      type: Boolean,
      required: true,
    },
    options: {
      type: Object,
      required: true,
    },
  },
  emits: ['update'],
  computed: {
    singleSelectFields() {
      return this.fields.filter((field) => field.type === 'single_select')
    },
    fieldId: {
      get() {
        return this.options.field_id || null
      },
      set(value) {
        this.$emit('update', { ...this.options, field_id: value })
      },
    },
  },
}
</script>

<template>
  <form @submit.prevent="submit">
    <FormGroup
      :error="fieldHasErrors('baserow_url')"
      :helper-text="$t('baserowDataSync.urlDescription')"
      required
      small-label
      class="margin-bottom-2"
    >
      <template #label>{{ $t('baserowDataSync.url') }}</template>
      <FormInput
        ref="baserow_url"
        v-model="v$.values.baserow_url.$model"
        size="large"
        :error="fieldHasErrors('baserow_url')"
        :disabled="disabled"
        @blur="v$.values.baserow_url.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.baserow_url.$errors[0]?.$message }}
      </template>
    </FormGroup>
    <FormGroup
      :error="fieldHasErrors('baserow_token')"
      :helper-text="$t('baserowDataSync.tokenDescription')"
      required
      small-label
      :protected-edit="update"
      class="margin-bottom-2"
      @enabled-protected-edit="values.baserow_token = ''"
      @disable-protected-edit="values.baserow_token = undefined"
    >
      <template #label>{{ $t('baserowDataSync.token') }}</template>
      <FormInput
        ref="baserow_token"
        v-model="v$.values.baserow_token.$model"
        size="large"
        type="password"
        :error="fieldHasErrors('baserow_token')"
        :disabled="disabled"
        @blur="v$.values.baserow_token.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.baserow_token.$errors[0]?.$message }}
      </template>
    </FormGroup>
    <FormGroup
      :error="fieldHasErrors('baserow_table_id')"
      :helper-text="$t('baserowDataSync.tableIdDescription')"
      required
      small-label
      class="margin-bottom-2"
    >
      <template #label>{{ $t('baserowDataSync.tableId') }}</template>
      <FormInput
        ref="baserow_table_id"
        v-model="v$.values.baserow_table_id.$model"
        size="large"
        type="number"
        :error="fieldHasErrors('baserow_table_id')"
        :disabled="disabled"
        @blur="v$.values.baserow_table_id.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.baserow_table_id.$errors[0]?.$message }}
      </template>
    </FormGroup>
  </form>
</template>

<script>
import { required, url, integer, minValue, requiredIf } from '@vuelidate/validators'
import { useVuelidate } from '@vuelidate/core'
import form from '@baserow/modules/core/mixins/form'

export default {
  name: 'BaserowDataSync',
  mixins: [form],
  props: {
    update: {
      type: Boolean,
      required: false,
      default: false,
    },
    disabled: {
      type: Boolean,
      required: false,
      default: false,
    },
  },
  setup() {
    return { v$: useVuelidate({ $lazy: true }) }
  },
  data() {
    return {
      allowedValues: ['baserow_url', 'baserow_token', 'baserow_table_id'],
      values: {
        baserow_url: '',
        baserow_token: this.update ? undefined : '',
        baserow_table_id: '',
      },
    }
  },
  validations() {
    return {
      values: {
        baserow_url: { required, url },
        baserow_token: {
          required: requiredIf(() => {
            return this.values.baserow_token !== undefined
          }),
        },
        baserow_table_id: { required, integer, minValue: minValue(1) },
      },
    }
  },
}
</script>

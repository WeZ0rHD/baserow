<template>
  <div class="file-field-form">
    <FormGroup
      small-label
      :label="$t('fieldFileSubForm.maxFileSize')"
      :helper-text="$t('fieldFileSubForm.maxFileSizeHelper')"
      :error="fieldHasErrors('max_file_size')"
    >
      <FormInput
        v-model="v$.values.max_file_size.$model"
        type="number"
        :to-value="(value) => (value === '' ? null : parseInt(value))"
        :error="fieldHasErrors('max_file_size')"
        @blur="v$.values.max_file_size.$touch"
      />
    </FormGroup>
  </div>
</template>

<script>
import { minValue } from '@vuelidate/validators'
import { useVuelidate } from '@vuelidate/core'
import form from '@baserow/modules/core/mixins/form'
import fieldSubForm from '@baserow/modules/database/mixins/fieldSubForm'

export default {
  name: 'FieldFileSubForm',
  mixins: [form, fieldSubForm],
  setup() {
    return { v$: useVuelidate({ $lazy: true }) }
  },
  data() {
    return {
      allowedValues: ['max_file_size'],
      values: {
        max_file_size: null,
      },
    }
  },
  validations() {
    return {
      values: {
        max_file_size: {
          minValue: minValue(1),
        },
      },
    }
  },
}
</script>

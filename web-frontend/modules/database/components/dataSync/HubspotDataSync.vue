<template>
  <form @submit.prevent="submit">
    <FormGroup
      :error="fieldHasErrors('hubspot_token')"
      :helper-text="$t('hubspotDataSync.tokenDescription')"
      required
      small-label
      :protected-edit="update"
      class="margin-bottom-2"
      @enabled-protected-edit="values.hubspot_token = ''"
      @disable-protected-edit="values.hubspot_token = undefined"
    >
      <template #label>{{ $t('hubspotDataSync.token') }}</template>
      <FormInput
        ref="hubspot_token"
        v-model="v$.values.hubspot_token.$model"
        size="large"
        type="password"
        :error="fieldHasErrors('hubspot_token')"
        :disabled="disabled"
        @blur="v$.values.hubspot_token.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.hubspot_token.$errors[0]?.$message }}
      </template>
    </FormGroup>
  </form>
</template>

<script>
import { required, requiredIf } from '@vuelidate/validators'
import { useVuelidate } from '@vuelidate/core'
import form from '@baserow/modules/core/mixins/form'

export default {
  name: 'HubspotDataSync',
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
      allowedValues: ['hubspot_token'],
      values: {
        hubspot_token: this.update ? undefined : '',
      },
    }
  },
  validations() {
    return {
      values: {
        hubspot_token: {
          required: requiredIf(() => {
            return this.values.hubspot_token !== undefined
          }),
        },
      },
    }
  },
}
</script>

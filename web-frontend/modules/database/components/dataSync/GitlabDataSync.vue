<template>
  <form @submit.prevent="submit">
    <FormGroup
      :error="fieldHasErrors('gitlab_project_id')"
      :helper-text="$t('gitlabDataSync.projectIdDescription')"
      required
      small-label
      class="margin-bottom-2"
    >
      <template #label>{{ $t('gitlabDataSync.projectId') }}</template>
      <FormInput
        ref="gitlab_project_id"
        v-model="v$.values.gitlab_project_id.$model"
        size="large"
        :error="fieldHasErrors('gitlab_project_id')"
        :disabled="disabled"
        @blur="v$.values.gitlab_project_id.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.gitlab_project_id.$errors[0]?.$message }}
      </template>
    </FormGroup>
    <FormGroup
      :error="fieldHasErrors('gitlab_token')"
      :helper-text="$t('gitlabDataSync.tokenDescription')"
      required
      small-label
      :protected-edit="update"
      class="margin-bottom-2"
      @enabled-protected-edit="values.gitlab_token = ''"
      @disable-protected-edit="values.gitlab_token = undefined"
    >
      <template #label>{{ $t('gitlabDataSync.token') }}</template>
      <FormInput
        ref="gitlab_token"
        v-model="v$.values.gitlab_token.$model"
        size="large"
        type="password"
        :error="fieldHasErrors('gitlab_token')"
        :disabled="disabled"
        @blur="v$.values.gitlab_token.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.gitlab_token.$errors[0]?.$message }}
      </template>
    </FormGroup>
  </form>
</template>

<script>
import { required, requiredIf } from '@vuelidate/validators'
import { useVuelidate } from '@vuelidate/core'
import form from '@baserow/modules/core/mixins/form'

export default {
  name: 'GitlabDataSync',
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
      allowedValues: ['gitlab_project_id', 'gitlab_token'],
      values: {
        gitlab_project_id: '',
        gitlab_token: this.update ? undefined : '',
      },
    }
  },
  validations() {
    return {
      values: {
        gitlab_project_id: { required },
        gitlab_token: {
          required: requiredIf(() => {
            return this.values.gitlab_token !== undefined
          }),
        },
      },
    }
  },
}
</script>

<template>
  <form @submit.prevent="submit">
    <FormGroup
      :error="fieldHasErrors('github_repository')"
      :helper-text="$t('githubDataSync.repositoryDescription')"
      required
      small-label
      class="margin-bottom-2"
    >
      <template #label>{{ $t('githubDataSync.repository') }}</template>
      <FormInput
        ref="github_repository"
        v-model="v$.values.github_repository.$model"
        size="large"
        :error="fieldHasErrors('github_repository')"
        :disabled="disabled"
        @blur="v$.values.github_repository.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.github_repository.$errors[0]?.$message }}
      </template>
    </FormGroup>
    <FormGroup
      :error="fieldHasErrors('github_token')"
      :helper-text="$t('githubDataSync.tokenDescription')"
      required
      small-label
      :protected-edit="update"
      class="margin-bottom-2"
      @enabled-protected-edit="values.github_token = ''"
      @disable-protected-edit="values.github_token = undefined"
    >
      <template #label>{{ $t('githubDataSync.token') }}</template>
      <FormInput
        ref="github_token"
        v-model="v$.values.github_token.$model"
        size="large"
        type="password"
        :error="fieldHasErrors('github_token')"
        :disabled="disabled"
        @blur="v$.values.github_token.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.github_token.$errors[0]?.$message }}
      </template>
    </FormGroup>
  </form>
</template>

<script>
import { required, requiredIf } from '@vuelidate/validators'
import { useVuelidate } from '@vuelidate/core'
import form from '@baserow/modules/core/mixins/form'

export default {
  name: 'GithubDataSync',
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
      allowedValues: ['github_repository', 'github_token'],
      values: {
        github_repository: '',
        github_token: this.update ? undefined : '',
      },
    }
  },
  validations() {
    return {
      values: {
        github_repository: { required },
        github_token: {
          required: requiredIf(() => {
            return this.values.github_token !== undefined
          }),
        },
      },
    }
  },
}
</script>

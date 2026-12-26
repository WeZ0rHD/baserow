<template>
  <form @submit.prevent="submit">
    <FormGroup
      :error="fieldHasErrors('jira_url')"
      :helper-text="$t('jiraDataSync.urlDescription')"
      required
      small-label
      class="margin-bottom-2"
    >
      <template #label>{{ $t('jiraDataSync.url') }}</template>
      <FormInput
        ref="jira_url"
        v-model="v$.values.jira_url.$model"
        size="large"
        :error="fieldHasErrors('jira_url')"
        :disabled="disabled"
        placeholder="https://your-domain.atlassian.net"
        @blur="v$.values.jira_url.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.jira_url.$errors[0]?.$message }}
      </template>
    </FormGroup>
    <FormGroup
      :error="fieldHasErrors('jira_email')"
      required
      small-label
      class="margin-bottom-2"
    >
      <template #label>{{ $t('jiraDataSync.email') }}</template>
      <FormInput
        ref="jira_email"
        v-model="v$.values.jira_email.$model"
        size="large"
        :error="fieldHasErrors('jira_email')"
        :disabled="disabled"
        @blur="v$.values.jira_email.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.jira_email.$errors[0]?.$message }}
      </template>
    </FormGroup>
    <FormGroup
      :error="fieldHasErrors('jira_token')"
      :helper-text="$t('jiraDataSync.tokenDescription')"
      required
      small-label
      :protected-edit="update"
      class="margin-bottom-2"
      @enabled-protected-edit="values.jira_token = ''"
      @disable-protected-edit="values.jira_token = undefined"
    >
      <template #label>{{ $t('jiraDataSync.token') }}</template>
      <FormInput
        ref="jira_token"
        v-model="v$.values.jira_token.$model"
        size="large"
        type="password"
        :error="fieldHasErrors('jira_token')"
        :disabled="disabled"
        @blur="v$.values.jira_token.$touch"
      >
      </FormInput>
      <template #error>
        {{ v$.values.jira_token.$errors[0]?.$message }}
      </template>
    </FormGroup>
    <FormGroup small-label class="margin-bottom-2">
      <template #label>{{ $t('jiraDataSync.projectKey') }}</template>
      <FormInput
        ref="jira_project_key"
        v-model="v$.values.jira_project_key.$model"
        size="large"
        :disabled="disabled"
      >
      </FormInput>
    </FormGroup>
  </form>
</template>

<script>
import { required, url, requiredIf } from '@vuelidate/validators'
import { useVuelidate } from '@vuelidate/core'
import form from '@baserow/modules/core/mixins/form'

export default {
  name: 'JiraDataSync',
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
      allowedValues: [
        'jira_url',
        'jira_email',
        'jira_token',
        'jira_project_key',
      ],
      values: {
        jira_url: '',
        jira_email: '',
        jira_token: this.update ? undefined : '',
        jira_project_key: '',
      },
    }
  },
  validations() {
    return {
      values: {
        jira_url: { required, url },
        jira_email: { required },
        jira_token: {
          required: requiredIf(() => {
            return this.values.jira_token !== undefined
          }),
        },
      },
    }
  },
}
</script>

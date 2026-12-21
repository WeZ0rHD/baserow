<template>
  <div class="workspace-sso">
    <h2 class="workspace-sso__title">{{ $t('workspaceSSO.title') }}</h2>
    <p class="workspace-sso__description">{{ $t('workspaceSSO.description') }}</p>
    <div v-if="loading" class="loading"></div>
    <form v-else @submit.prevent="save">
      <FormGroup small-label class="margin-bottom-2">
        <Checkbox v-model="values.enabled">{{
          $t('workspaceSSO.enabled')
        }}</Checkbox>
      </FormGroup>
      <FormGroup small-label :label="$t('workspaceSSO.clientId')" class="margin-bottom-2">
        <FormInput v-model="values.client_id"></FormInput>
      </FormGroup>
      <FormGroup
        small-label
        :label="$t('workspaceSSO.clientSecret')"
        :helper-text="$t('workspaceSSO.clientSecretDescription')"
        class="margin-bottom-2"
      >
        <FormInput v-model="values.client_secret" type="password"></FormInput>
      </FormGroup>
      <FormGroup
        small-label
        :label="$t('workspaceSSO.authorizationEndpoint')"
        class="margin-bottom-2"
      >
        <FormInput
          v-model="values.authorization_endpoint"
          placeholder="https://idp.example.com/authorize"
        ></FormInput>
      </FormGroup>
      <FormGroup small-label :label="$t('workspaceSSO.tokenEndpoint')" class="margin-bottom-2">
        <FormInput
          v-model="values.token_endpoint"
          placeholder="https://idp.example.com/token"
        ></FormInput>
      </FormGroup>
      <FormGroup
        small-label
        :label="$t('workspaceSSO.userinfoEndpoint')"
        class="margin-bottom-2"
      >
        <FormInput
          v-model="values.userinfo_endpoint"
          placeholder="https://idp.example.com/userinfo"
        ></FormInput>
      </FormGroup>
      <FormGroup small-label :label="$t('workspaceSSO.scopes')" class="margin-bottom-2">
        <FormInput v-model="values.scopes"></FormInput>
      </FormGroup>
      <Button type="primary" :loading="saving" :disabled="saving">
        {{ $t('workspaceSSO.save') }}
      </Button>
    </form>
  </div>
</template>

<script>
import WorkspaceSSOService from '@baserow/modules/core/services/workspaceSSO'
import { notifyIf } from '@baserow/modules/core/utils/error'

export default {
  name: 'SSOWorkspaceSettings',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      loading: true,
      saving: false,
      values: {
        enabled: false,
        client_id: '',
        client_secret: '',
        authorization_endpoint: '',
        token_endpoint: '',
        userinfo_endpoint: '',
        scopes: 'openid email profile',
      },
    }
  },
  async mounted() {
    try {
      const { data } = await WorkspaceSSOService(this.$client).fetch(
        this.workspace.id
      )
      this.values = { ...this.values, ...data, client_secret: '' }
    } catch (error) {
      notifyIf(error, 'workspace')
    } finally {
      this.loading = false
    }
  },
  methods: {
    async save() {
      if (this.saving) {
        return
      }
      this.saving = true
      try {
        const { data } = await WorkspaceSSOService(this.$client).update(
          this.workspace.id,
          this.values
        )
        this.values = { ...this.values, ...data, client_secret: '' }
      } catch (error) {
        notifyIf(error, 'workspace')
      } finally {
        this.saving = false
      }
    },
  },
}
</script>

<template>
  <form @submit.prevent>
    <FormGroup
      :label="$t('openIdConnectAppAuthProviderForm.nameLabel')"
      small-label
      class="margin-bottom-2"
    >
      <FormInput
        v-model="values.name"
        :placeholder="$t('openIdConnectAppAuthProviderForm.namePlaceholder')"
      />
    </FormGroup>
    <FormGroup
      :label="$t('openIdConnectAppAuthProviderForm.authorizationEndpointLabel')"
      small-label
      required
      class="margin-bottom-2"
    >
      <FormInput
        v-model="values.authorization_endpoint"
        placeholder="https://idp.example.com/authorize"
      />
    </FormGroup>
    <FormGroup
      :label="$t('openIdConnectAppAuthProviderForm.tokenEndpointLabel')"
      small-label
      required
      class="margin-bottom-2"
    >
      <FormInput
        v-model="values.token_endpoint"
        placeholder="https://idp.example.com/token"
      />
    </FormGroup>
    <FormGroup
      :label="$t('openIdConnectAppAuthProviderForm.userinfoEndpointLabel')"
      small-label
      required
      class="margin-bottom-2"
    >
      <FormInput
        v-model="values.userinfo_endpoint"
        placeholder="https://idp.example.com/userinfo"
      />
    </FormGroup>
    <FormGroup
      :label="$t('openIdConnectAppAuthProviderForm.clientIdLabel')"
      small-label
      required
      class="margin-bottom-2"
    >
      <FormInput v-model="values.client_id" />
    </FormGroup>
    <FormGroup
      :label="$t('openIdConnectAppAuthProviderForm.clientSecretLabel')"
      small-label
      class="margin-bottom-2"
    >
      <FormInput
        v-model="values.client_secret"
        type="password"
        :placeholder="
          $t('openIdConnectAppAuthProviderForm.clientSecretPlaceholder')
        "
      />
    </FormGroup>
    <FormGroup
      :label="$t('openIdConnectAppAuthProviderForm.scopesLabel')"
      small-label
      class="margin-bottom-2"
    >
      <FormInput v-model="values.scopes" />
    </FormGroup>
  </form>
</template>

<script>
import authProviderForm from '@baserow/modules/core/mixins/authProviderForm'

export default {
  name: 'OpenIdConnectAppAuthProviderForm',
  mixins: [authProviderForm],
  data() {
    return {
      values: {
        name: '',
        authorization_endpoint: '',
        token_endpoint: '',
        userinfo_endpoint: '',
        client_id: '',
        client_secret: '',
        scopes: 'openid email profile',
      },
      allowedValues: [
        'name',
        'authorization_endpoint',
        'token_endpoint',
        'userinfo_endpoint',
        'client_id',
        'client_secret',
        'scopes',
      ],
    }
  },
}
</script>

<template>
  <div class="oidc-login">
    <template v-for="authProvider in authProviders" :key="authProvider.id">
      <ABButton :disabled="readOnly" @click.prevent="login(authProvider)">
        {{ getLabel(authProvider) }}
      </ABButton>
    </template>
  </div>
</template>

<script>
export default {
  name: 'OpenIdConnectLogin',
  props: {
    userSource: { type: Object, required: true },
    authProviders: { type: Array, required: true },
    authProviderType: { type: Object, required: true },
    loginButtonLabel: { type: String, required: false, default: '' },
    readOnly: { type: Boolean, required: false, default: false },
    authenticate: { type: Function, required: false, default: () => {} },
    beforeLogin: {
      type: Function,
      required: false,
      default: () => () => {},
    },
    afterLogin: {
      type: Function,
      required: false,
      default: () => () => {},
    },
  },
  methods: {
    getLabel(authProvider) {
      const login = this.loginButtonLabel || this.$t('action.login')
      const providerName =
        this.authProviderType.getProviderName(authProvider)
      return `${login} (${providerName})`
    },
    async login(authProvider) {
      if (this.readOnly) {
        return
      }
      await this.beforeLogin()
      window.location = this.authProviderType.getLoginUrl(
        this.userSource,
        authProvider
      )
    },
  },
}
</script>

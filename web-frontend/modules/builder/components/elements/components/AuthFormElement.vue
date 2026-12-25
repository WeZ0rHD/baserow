<template>
  <div v-if="hasAtLeastOneLoginOption" class="auth-form-element">
    <template
      v-for="appAuthType in appAuthProviderTypes"
      :key="appAuthType.type"
    >
      <div
        v-if="hasAtLeastOneProvider(appAuthType)"
        class="auth-form-element__provider"
      >
        <component
          :is="appAuthType.component"
          :user-source="selectedUserSource"
          :auth-provider-type="appAuthType"
          :auth-providers="appAuthProviderPerTypes[appAuthType.type]"
          :login-button-label="resolvedLoginButtonLabel"
          :before-login="beforeLogin"
          :after-login="afterLogin"
          :read-only="isEditMode"
          :authenticate="authenticateWithCredentials"
        />
      </div>
    </template>
  </div>
  <p v-else>
    {{ $t('authFormElement.selectOrConfigureUserSourceFirst') }}
  </p>
</template>

<script>
import { mapActions } from 'vuex'
import element from '@baserow/modules/builder/mixins/element'
import { ensureString } from '@baserow/modules/core/utils/validator'

export default {
  name: 'AuthFormElement',
  mixins: [element],
  props: {
    element: {
      type: Object,
      required: true,
    },
  },
  computed: {
    isAuthenticated() {
      return this.$store.getters['userSourceUser/isAuthenticated'](this.builder)
    },
    selectedUserSource() {
      if (!this.element.user_source_id) {
        return null
      }
      return this.$store.getters['userSource/getUserSourceById'](
        this.builder,
        this.element.user_source_id
      )
    },
    selectedUserSourceType() {
      if (!this.selectedUserSource) {
        return null
      }
      return this.$registry.get('userSource', this.selectedUserSource.type)
    },
    authProviders() {
      return this.selectedUserSource?.auth_providers || []
    },
    appAuthProviderTypes() {
      return this.$registry.getOrderedList('appAuthProvider')
    },
    appAuthProviderPerTypes() {
      return Object.fromEntries(
        this.appAuthProviderTypes.map((authType) => [
          authType.type,
          this.authProviders.filter(({ type }) => type === authType.type),
        ])
      )
    },
    loginOptions() {
      if (!this.selectedUserSourceType) {
        return {}
      }
      return this.selectedUserSourceType.getLoginOptions(
        this.selectedUserSource
      )
    },
    hasAtLeastOneLoginOption() {
      return Object.keys(this.loginOptions).length > 0
    },
    resolvedLoginButtonLabel() {
      return (
        ensureString(this.resolveFormula(this.element.login_button_label)) ||
        this.$t('action.login')
      )
    },
  },
  methods: {
    ...mapActions({
      actionForceUpdateElement: 'element/forceUpdate',
      userLogoff: 'userSourceUser/logoff',
      userAuthenticate: 'userSourceUser/authenticate',
    }),
    hasAtLeastOneProvider(authProviderType) {
      return (
        (this.appAuthProviderPerTypes[authProviderType.getType()]?.length ||
          0) > 0
      )
    },
    async beforeLogin() {
      if (this.isAuthenticated) {
        await this.userLogoff({ application: this.builder })
        await this.$nextTick()
      }
    },
    async authenticateWithCredentials(credentials) {
      await this.userAuthenticate({
        application: this.builder,
        userSource: this.selectedUserSource,
        credentials,
        setCookie: this.mode === 'public',
      })
    },
    async afterLogin() {
      const event = this.elementType.getEventByName(
        this.element,
        'after_login'
      )
      if (event) {
        await this.fireEvent(event)
      }
    },
  },
}
</script>

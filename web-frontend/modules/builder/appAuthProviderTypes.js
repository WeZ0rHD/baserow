import { AppAuthProviderType } from '@baserow/modules/core/appAuthProviderTypes'
import LocalBaserowPasswordLogin from '@baserow/modules/builder/components/userSource/LocalBaserowPasswordLogin'
import LocalBaserowPasswordAppAuthProviderForm from '@baserow/modules/builder/components/userSource/LocalBaserowPasswordAppAuthProviderForm'
import OpenIdConnectLogin from '@baserow/modules/builder/components/userSource/OpenIdConnectLogin'
import OpenIdConnectAppAuthProviderForm from '@baserow/modules/builder/components/userSource/OpenIdConnectAppAuthProviderForm'
import { PasswordFieldType } from '@baserow/modules/database/fieldTypes'

export class LocalBaserowPasswordAppAuthProviderType extends AppAuthProviderType {
  static getType() {
    return 'local_baserow_password'
  }

  getName() {
    return this.app.$i18n.t('appAuthProviderTypes.localBaserowPassword')
  }

  getProviderName(provider) {
    return this.getName()
  }

  get component() {
    return LocalBaserowPasswordLogin
  }

  get formComponent() {
    return LocalBaserowPasswordAppAuthProviderForm
  }

  get allowedPasswordFieldTypes() {
    return [PasswordFieldType.getType()]
  }

  getLoginOptions(authProvider) {
    if (authProvider.password_field_id) {
      return {}
    }
    return null
  }

  canCreateNew(appAuthProviderPerTypes) {
    return !appAuthProviderPerTypes[this.getType()]?.length
  }

  getOrder() {
    return 10
  }
}

export class OpenIdConnectAppAuthProviderType extends AppAuthProviderType {
  static getType() {
    return 'openid_connect'
  }

  getName() {
    return this.app.$i18n.t('appAuthProviderTypes.openIdConnect')
  }

  getProviderName(provider) {
    return provider.name || this.getName()
  }

  get component() {
    return OpenIdConnectLogin
  }

  get formComponent() {
    return OpenIdConnectAppAuthProviderForm
  }

  getLoginOptions(authProvider) {
    if (
      authProvider.authorization_endpoint &&
      authProvider.client_id
    ) {
      return {}
    }
    return null
  }

  getAuthToken(userSource, authProvider, route) {
    const queryParamName = `user_source_oidc_token__${userSource.id}`
    let found = route.query[queryParamName]
    if (Array.isArray(found)) {
      found = found[0]
    }
    if (found) {
      const currentUrl = new URL(window.location.href)
      currentUrl.searchParams.delete(queryParamName)
      window.history.replaceState({}, document.title, currentUrl.toString())
    }
    return found || null
  }

  handleError(userSource, authProvider, route) {
    const queryParamName = `oidc_error__${userSource.id}`
    let errorCode = route.query[queryParamName]
    if (Array.isArray(errorCode)) {
      errorCode = errorCode[0]
    }
    if (errorCode) {
      return {
        message: this.app.$i18n.t('appAuthProviderTypes.oidcLoginError'),
        code: 500,
      }
    }
    return null
  }

  getLoginUrl(userSource, authProvider) {
    const backendUrl = this.app.$config.public.publicBackendUrl
    const loginUrl = new URL(
      `${backendUrl}/api/user-source/${encodeURIComponent(
        userSource.uid
      )}/sso/oidc/${authProvider.id}/login/`
    )
    loginUrl.searchParams.set('redirect_uri', window.location.href)
    return loginUrl.toString()
  }

  getOrder() {
    return 50
  }
}

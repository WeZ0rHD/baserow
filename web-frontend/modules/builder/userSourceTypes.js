import { UserSourceType } from '@baserow/modules/core/userSourceTypes'
import { LocalBaserowIntegrationType } from '@baserow/modules/integrations/localBaserow/integrationTypes'
import LocalBaserowUserSourceForm from '@baserow/modules/builder/components/userSource/LocalBaserowUserSourceForm'
import localBaserowIntegration from '@baserow/modules/integrations/localBaserow/assets/images/localBaserowIntegration.svg?url'
import {
  EmailFieldType,
  FormulaFieldType,
  LongTextFieldType,
  NumberFieldType,
  SingleSelectFieldType,
  TextFieldType,
  UUIDFieldType,
} from '@baserow/modules/database/fieldTypes'

export class LocalBaserowUserSourceType extends UserSourceType {
  static getType() {
    return 'local_baserow'
  }

  get integrationType() {
    return this.app.$registry.get(
      'integration',
      LocalBaserowIntegrationType.getType()
    )
  }

  get name() {
    return this.app.$i18n.t('userSourceType.localBaserow')
  }

  get image() {
    return localBaserowIntegration
  }

  get allowedEmailFieldTypes() {
    return [
      TextFieldType.getType(),
      LongTextFieldType.getType(),
      EmailFieldType.getType(),
    ]
  }

  get allowedNameFieldTypes() {
    return [
      TextFieldType.getType(),
      LongTextFieldType.getType(),
      EmailFieldType.getType(),
      NumberFieldType.getType(),
      UUIDFieldType.getType(),
    ]
  }

  get allowedRoleFieldTypes() {
    return [
      TextFieldType.getType(),
      SingleSelectFieldType.getType(),
      FormulaFieldType.getType(),
    ]
  }

  genUid(userSource) {
    return `${userSource.id}_${userSource.table_id || 0}_${
      userSource.email_field_id || 0
    }_${userSource.role_field_id || 0}`
  }

  supportedTables(tables) {
    return tables.filter((table) => !table.is_data_sync)
  }

  getSummary(userSource) {
    const application = this.app.$store.getters['application/get'](
      userSource.application_id
    )
    const integration = this.app.$store.getters[
      'integration/getIntegrationById'
    ](application, userSource.integration_id)

    if (!integration) {
      return this.app.$i18n.t('localBaserowUserSourceType.notConfigured')
    }

    const databases = integration.context_data?.databases || []
    const table = databases
      .flatMap((database) => database.tables)
      .find(({ id }) => id === userSource.table_id)

    if (!table) {
      return `${integration.name} - ${this.app.$i18n.t(
        'localBaserowUserSourceType.notConfigured'
      )}`
    }

    const parts = [integration.name, table.name]
    if (!userSource.email_field_id || !userSource.name_field_id) {
      parts.push(this.app.$i18n.t('localBaserowUserSourceType.notConfigured'))
    } else if (userSource.user_count_updated_at) {
      parts.push(
        this.app.$i18n.t('userSourceType.userCountSummary', {
          count: userSource.user_count,
        })
      )
    }
    return parts.join(' - ')
  }

  get formComponent() {
    return LocalBaserowUserSourceForm
  }

  getLoginOptions(userSource) {
    if (!userSource.email_field_id || !userSource.name_field_id) {
      return {}
    }

    return userSource.auth_providers.reduce((result, authProvider) => {
      if (!result[authProvider.type]) {
        result[authProvider.type] = []
      }
      const loginOptions = this.app.$registry
        .get('appAuthProvider', authProvider.type)
        .getLoginOptions(authProvider)
      if (loginOptions) {
        result[authProvider.type].push(loginOptions)
      }
      return result
    }, {})
  }

  getOrder() {
    return 10
  }
}

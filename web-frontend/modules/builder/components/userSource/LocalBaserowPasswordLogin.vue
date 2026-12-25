<template>
  <form class="auth-form-element" @submit.prevent="onLogin">
    <Error :error="error"></Error>
    <ABFormGroup
      :label="$t('authFormElement.email')"
      :error-message="getFirstErrorMessage('email')"
      :autocomplete="readOnly ? 'off' : ''"
      required
    >
      <ABInput
        v-model="v$.values.email.$model"
        :placeholder="$t('authFormElement.emailPlaceholder')"
        @blur="v$.values.email.$touch"
      />
    </ABFormGroup>
    <ABFormGroup
      :label="$t('authFormElement.password')"
      :error-message="getFirstErrorMessage('password')"
      :autocomplete="readOnly ? 'off' : ''"
      required
    >
      <ABInput
        ref="passwordInput"
        v-model="v$.values.password.$model"
        type="password"
        :placeholder="$t('authFormElement.passwordPlaceholder')"
        @blur="v$.values.password.$touch"
      />
    </ABFormGroup>
    <div class="auth-form__footer">
      <ABButton :disabled="readOnly || v$.$error" :loading="loading" size="large">
        {{ loginButtonLabel || $t('action.login') }}
      </ABButton>
    </div>
  </form>
</template>

<script>
import { useVuelidate } from '@vuelidate/core'
import { reactive, getCurrentInstance } from 'vue'
import form from '@baserow/modules/core/mixins/form'
import error from '@baserow/modules/core/mixins/error'
import { required, email, helpers } from '@vuelidate/validators'

export default {
  name: 'LocalBaserowPasswordLogin',
  mixins: [form, error],
  props: {
    userSource: { type: Object, required: true },
    authProviders: { type: Array, required: true },
    authProviderType: { type: Object, required: true },
    loginButtonLabel: { type: String, required: false, default: '' },
    readOnly: { type: Boolean, required: false, default: false },
    authenticate: { type: Function, required: true },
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
  setup() {
    const instance = getCurrentInstance()
    const values = reactive({ email: '', password: '' })
    const rules = {
      values: {
        email: {
          required: helpers.withMessage(
            instance.proxy.$t('error.requiredField'),
            required
          ),
          email: helpers.withMessage(
            instance.proxy.$t('error.invalidEmail'),
            email
          ),
        },
        password: {
          required: helpers.withMessage(
            instance.proxy.$t('error.requiredField'),
            required
          ),
        },
      },
    }
    const v$ = useVuelidate(rules, { values }, { $lazy: true })
    return { values, v$, loading: false }
  },
  methods: {
    async onLogin() {
      if (this.readOnly) {
        return
      }
      await this.beforeLogin()
      this.v$.$touch()
      if (this.v$.$invalid) {
        return
      }
      this.loading = true
      this.hideError()
      try {
        await this.authenticate({
          email: this.values.email,
          password: this.values.password,
        })
        this.values.password = ''
        this.v$.$reset()
        await this.afterLogin()
      } catch (e) {
        if (e.handler && e.handler.response?.status === 401) {
          this.values.password = ''
          this.$nextTick(() => {
            if (this.$refs.passwordInput?.focus) {
              this.$refs.passwordInput.focus()
            }
          })
          this.showError({
            title: this.$t('appAuthProviderTypes.invalidCredentials'),
            message: '',
          })
        } else if (e.handler) {
          this.handleError(e)
        } else {
          throw e
        }
      } finally {
        this.loading = false
      }
    },
  },
}
</script>

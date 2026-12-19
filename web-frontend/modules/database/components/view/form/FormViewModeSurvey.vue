<template>
  <div>
    <form v-if="!submitted" class="form-view__body" @submit.prevent="next">
      <div class="form-view__heading">
        <h1 v-if="title !== ''" class="form-view__title">{{ title }}</h1>
        <!-- prettier-ignore -->
        <p
          v-if="description !== ''"
          class="form-view__description whitespace-pre-wrap"
        >{{ description }}</p>
      </div>
      <template v-if="visibleFields.length > 0">
        <div class="survey-view__progress">
          <div
            class="survey-view__progress-bar"
            :style="{ width: progress + '%' }"
          ></div>
        </div>
        <div class="survey-view__step">
          <div class="survey-view__step-counter">
            {{
              $t('formViewModeSurvey.question', {
                current: currentIndex + 1,
                total: visibleFields.length,
              })
            }}
          </div>
          <FormPageField
            v-if="currentField"
            :key="currentField.field.id"
            :value="values['field_' + currentField.field.id]"
            :slug="$route.params.slug"
            :field="currentField"
            @input="updateValue('field_' + currentField.field.id, $event)"
          ></FormPageField>
        </div>
        <div class="form-view__actions">
          <FormViewPoweredBy v-if="showLogo"></FormViewPoweredBy>
          <div class="form-view__submit survey-view__navigation">
            <Button
              v-if="currentIndex > 0"
              type="secondary"
              size="large"
              @click.prevent="previous"
            >
              {{ $t('formViewModeSurvey.previous') }}
            </Button>
            <Button
              type="primary"
              size="large"
              :loading="loading"
              :disabled="loading"
            >
              {{ isLastStep ? submitText : $t('formViewModeSurvey.next') }}
            </Button>
          </div>
        </div>
      </template>
      <p v-else class="form-view__description">
        {{ $t('formViewModeSurvey.noFields') }}
      </p>
    </form>
    <FormViewSubmitted
      v-else-if="submitted"
      :is-redirect="isRedirect"
      :submit-action-redirect-url="submitActionRedirectUrl"
      :submit-action-message="submitActionMessage"
      :show-logo="showLogo"
    ></FormViewSubmitted>
  </div>
</template>

<script>
import baseFormViewMode from '@baserow/modules/database/mixins/baseFormViewMode'
import FormPageField from '@baserow/modules/database/components/view/form/FormPageField'
import FormViewPoweredBy from '@baserow/modules/database/components/view/form/FormViewPoweredBy'
import FormViewSubmitted from '@baserow/modules/database/components/view/form/FormViewSubmitted'

export default {
  name: 'FormViewModeSurvey',
  components: {
    FormViewSubmitted,
    FormPageField,
    FormViewPoweredBy,
  },
  mixins: [baseFormViewMode],
  emits: ['submit'],
  data() {
    return {
      currentIndex: 0,
    }
  },
  computed: {
    currentField() {
      return this.visibleFields[this.currentIndex] || null
    },
    isLastStep() {
      return this.currentIndex >= this.visibleFields.length - 1
    },
    progress() {
      if (this.visibleFields.length === 0) {
        return 0
      }
      return Math.round(
        ((this.currentIndex + 1) / this.visibleFields.length) * 100
      )
    },
  },
  watch: {
    visibleFields: {
      handler() {
        if (this.currentIndex > this.visibleFields.length - 1) {
          this.currentIndex = Math.max(this.visibleFields.length - 1, 0)
        }
      },
      deep: true,
    },
  },
  methods: {
    next() {
      if (this.isLastStep) {
        this.$emit('submit')
      } else {
        this.currentIndex += 1
      }
    },
    previous() {
      if (this.currentIndex > 0) {
        this.currentIndex -= 1
      }
    },
  },
}
</script>

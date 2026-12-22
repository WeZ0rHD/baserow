<template>
  <div>
    <FormGroup :label="$t('aiFieldForm.prompt')" required>
      <FormInput
        v-model="values.ai_prompt"
        type="textarea"
        :rows="4"
        :placeholder="$t('aiFieldForm.promptPlaceholder')"
      ></FormInput>
    </FormGroup>
    <FormGroup :label="$t('aiFieldForm.provider')">
      <Dropdown v-model="values.ai_generative_ai_type">
        <DropdownItem
          :name="$t('aiFieldForm.defaultProvider')"
          :value="null"
        ></DropdownItem>
        <DropdownItem
          v-for="type in generativeAiTypes"
          :key="type.type"
          :name="type.getName()"
          :value="type.type"
        ></DropdownItem>
      </Dropdown>
    </FormGroup>
    <FormGroup :label="$t('aiFieldForm.model')">
      <FormInput
        v-model="values.ai_generative_ai_model"
        type="text"
        :placeholder="$t('aiFieldForm.modelPlaceholder')"
      ></FormInput>
    </FormGroup>
  </div>
</template>

<script>
import form from '@baserow/modules/core/mixins/form'
import fieldSubForm from '@baserow/modules/database/mixins/fieldSubForm'

export default {
  name: 'AiFieldForm',
  mixins: [form, fieldSubForm],
  data() {
    return {
      allowedValues: [
        'ai_prompt',
        'ai_generative_ai_type',
        'ai_generative_ai_model',
      ],
      values: {
        ai_prompt: '',
        ai_generative_ai_type: null,
        ai_generative_ai_model: '',
      },
    }
  },
  computed: {
    generativeAiTypes() {
      return this.$registry.getOrderedList('generativeAIModel')
    },
  },
  methods: {
    isFormValid() {
      return this.values.ai_prompt.trim() !== ''
    },
  },
}
</script>

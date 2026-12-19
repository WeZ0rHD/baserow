<template>
  <div class="grid-view__cell">
    <div class="grid-field-ai">
      <div class="grid-field-ai__value">{{ value }}</div>
      <a
        v-if="!readOnly && row && Number.isInteger(row.id)"
        class="grid-field-ai__generate"
        :class="{ 'grid-field-ai__generate--loading': generating }"
        :title="$t('aiField.generate')"
        @click.stop.prevent="generate"
      >
        <i class="iconoir-circle-spark"></i>
      </a>
    </div>
  </div>
</template>

<script>
import { notifyIf } from '@baserow/modules/core/utils/error'
import AiFieldService from '@baserow/modules/database/services/aiField'

export default {
  name: 'GridViewFieldAi',
  props: {
    field: {
      type: Object,
      required: true,
    },
    value: {
      type: String,
      required: false,
      default: null,
    },
    row: {
      type: Object,
      required: true,
    },
    readOnly: {
      type: Boolean,
      required: true,
    },
    selected: {
      type: Boolean,
      required: false,
      default: false,
    },
    storePrefix: {
      type: String,
      required: false,
      default: '',
    },
  },
  emits: ['update'],
  data() {
    return {
      generating: false,
    }
  },
  methods: {
    async generate() {
      if (this.generating) {
        return
      }
      this.generating = true
      try {
        const { data } = await AiFieldService(this.$client).generate(
          this.field.id,
          [this.row.id]
        )
        const newValue = data.values[this.row.id]
        if (newValue !== undefined) {
          this.$emit('update', newValue, this.value)
        }
      } catch (error) {
        notifyIf(error, 'field')
      } finally {
        this.generating = false
      }
    },
  },
}
</script>

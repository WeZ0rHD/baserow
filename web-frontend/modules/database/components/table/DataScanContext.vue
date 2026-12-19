<template>
  <li class="header__filter-item">
    <a ref="contextLink" class="header__filter-link" @click="open">
      <i class="header__filter-icon iconoir-search"></i>
      <span class="header__filter-name">{{ $t('dataScan.button') }}</span>
    </a>
    <Context ref="context" max-height-if-outside-viewport>
      <div class="data-scan">
        <div v-if="loading" class="loading"></div>
        <template v-else-if="result">
          <p class="data-scan__summary">
            {{ $t('dataScan.summary', { rows: result.scanned_rows }) }}
          </p>
          <div v-if="result.fields.length === 0" class="data-scan__empty">
            {{ $t('dataScan.empty') }}
          </div>
          <div
            v-for="finding in result.fields"
            :key="finding.field_id"
            class="data-scan__field"
          >
            <div class="data-scan__field-name">
              {{ getFieldName(finding.field_id) }}
            </div>
            <div
              v-for="entry in finding.types"
              :key="entry.type"
              class="data-scan__entry"
            >
              <Badge color="orange">{{ entry.type }}</Badge>
              <span class="data-scan__count">{{ entry.count }}</span>
              <span class="data-scan__samples">{{ entry.samples.join(', ') }}</span>
            </div>
          </div>
        </template>
      </div>
    </Context>
  </li>
</template>

<script>
import DataScanService from '@baserow/modules/database/services/dataScan'
import { notifyIf } from '@baserow/modules/core/utils/error'

export default {
  name: 'DataScanContext',
  props: {
    tableId: {
      type: Number,
      required: true,
    },
    fields: {
      type: Array,
      required: true,
    },
  },
  data() {
    return {
      result: null,
      loading: false,
    }
  },
  methods: {
    async open() {
      this.$refs.context.toggle(this.$refs.contextLink, 'bottom', 'left', 4)
      if (this.result !== null || this.loading) {
        return
      }
      this.loading = true
      try {
        const { data } = await DataScanService(this.$client).scan(this.tableId)
        this.result = data
      } catch (error) {
        notifyIf(error, 'table')
      } finally {
        this.loading = false
      }
    },
    getFieldName(fieldId) {
      const field = this.fields.find((item) => item.id === fieldId)
      return field ? field.name : String(fieldId)
    },
  },
}
</script>

<template>
  <div class="timeline-view">
    <div v-if="!startDateField" class="timeline-view__empty">
      {{ $t('timelineView.noDateField') }}
    </div>
    <template v-else>
      <div class="timeline-view__toolbar">
        <a
          v-if="!readOnly && startDateField"
          class="timeline-view__add"
          @click="createRow"
        >
          {{ $t('timelineView.addRow') }}
        </a>
      </div>
      <div class="timeline-view__scroll">
        <div class="timeline-view__months">
          <div
            v-for="month in months"
            :key="month.key"
            class="timeline-view__month"
            :style="{ left: month.left + '%', width: month.width + '%' }"
          >
            {{ month.label }}
          </div>
        </div>
        <div class="timeline-view__rows">
          <div v-for="row in rowsWithDates" :key="row.id" class="timeline-view__row">
            <div class="timeline-view__row-label" @click="editRow(row)">
              {{ getPrimaryValue(row) }}
            </div>
            <div class="timeline-view__track">
              <div
                class="timeline-view__bar"
                :style="{ left: row.left + '%', width: row.width + '%' }"
                @click="editRow(row)"
              ></div>
            </div>
          </div>
        </div>
      </div>
    </template>
    <RowEditModal
      v-if="canShowRowModal"
      ref="rowEditModal"
      :database="database"
      :table="table"
      :view="view"
      :all-fields-in-table="fields"
      :primary-is-sortable="true"
      :visible-fields="fields"
      :hidden-fields="[]"
      :rows="rows"
      :read-only="readOnly"
      @update="updateValue"
      @field-updated="$emit('refresh', $event)"
      @field-deleted="$emit('refresh')"
      @refresh-row="refreshRow"
    >
    </RowEditModal>
  </div>
</template>

<script>
import { notifyIf } from '@baserow/modules/core/utils/error'
import RowEditModal from '@baserow/modules/database/components/row/RowEditModal'
import { populateRow } from '@baserow/modules/database/store/view/timeline'
import { clone } from '@baserow/modules/core/utils/object'

const DAY_MS = 24 * 60 * 60 * 1000

export default {
  name: 'TimelineView',
  components: { RowEditModal },
  props: {
    fields: {
      type: Array,
      required: true,
    },
    view: {
      type: Object,
      required: true,
    },
    table: {
      type: Object,
      required: true,
    },
    database: {
      type: Object,
      required: true,
    },
    readOnly: {
      type: Boolean,
      required: true,
    },
    storePrefix: {
      type: String,
      required: true,
    },
  },
  emits: ['refresh', 'selected-row'],
  computed: {
    locale() {
      return (this.$i18n && this.$i18n.locale) || 'en'
    },
    rows() {
      return this.$store.getters[this.storePrefix + 'view/timeline/getRows'].filter(
        (row) => row !== null
      )
    },
    primaryField() {
      return this.fields.find((field) => field.primary) || this.fields[0]
    },
    startDateField() {
      const configured = this.fields.find(
        (field) => field.id === this.view.start_date_field
      )
      if (configured && configured.type === 'date') {
        return configured
      }
      return null
    },
    endDateField() {
      const configured = this.fields.find(
        (field) => field.id === this.view.end_date_field
      )
      if (configured && configured.type === 'date') {
        return configured
      }
      return null
    },
    canShowRowModal() {
      return this.$registry.get('view', this.view.type).canShowRowModal()
    },
    dateRange() {
      const dates = []
      this.rows.forEach((row) => {
        const start = this.getRowStart(row)
        const end = this.getRowEnd(row)
        if (start) dates.push(start)
        if (end) dates.push(end)
      })
      if (dates.length === 0) {
        return null
      }
      const min = Math.min(...dates)
      const max = Math.max(...dates)
      const startDate = new Date(min)
      const endDate = new Date(max)
      const rangeStart = Date.UTC(
        startDate.getUTCFullYear(),
        startDate.getUTCMonth(),
        1
      )
      const rangeEnd = Date.UTC(
        endDate.getUTCFullYear(),
        endDate.getUTCMonth() + 1,
        1
      )
      return { start: rangeStart, end: Math.max(rangeEnd, rangeStart + DAY_MS) }
    },
    months() {
      if (!this.dateRange) {
        return []
      }
      const { start, end } = this.dateRange
      const total = end - start
      const formatter = new Intl.DateTimeFormat(this.locale, {
        month: 'short',
        year: 'numeric',
        timeZone: 'UTC',
      })
      const months = []
      const cursor = new Date(start)
      while (cursor.getTime() < end) {
        const monthStart = Date.UTC(
          cursor.getUTCFullYear(),
          cursor.getUTCMonth(),
          1
        )
        const nextMonth = Date.UTC(
          cursor.getUTCFullYear(),
          cursor.getUTCMonth() + 1,
          1
        )
        months.push({
          key: monthStart,
          label: formatter.format(new Date(monthStart)),
          left: ((monthStart - start) / total) * 100,
          width: ((Math.min(nextMonth, end) - monthStart) / total) * 100,
        })
        cursor.setUTCMonth(cursor.getUTCMonth() + 1)
      }
      return months
    },
    rowsWithDates() {
      if (!this.dateRange) {
        return []
      }
      const { start, end } = this.dateRange
      const total = end - start
      return this.rows
        .map((row) => {
          const rowStart = this.getRowStart(row)
          const rowEnd = this.getRowEnd(row)
          if (!rowStart) {
            return null
          }
          const barStart = Math.max(rowStart, start)
          const barEnd = Math.min(rowEnd || rowStart + DAY_MS, end)
          return {
            id: row.id,
            row,
            left: ((barStart - start) / total) * 100,
            width: Math.max(((barEnd - barStart) / total) * 100, 0.5),
          }
        })
        .filter((item) => item !== null)
        .sort((a, b) => a.left - b.left)
    },
  },
  methods: {
    async createRow() {
      const field = this.startDateField
      if (!field) {
        return
      }
      try {
        await this.$store.dispatch(this.storePrefix + 'view/timeline/createNewRow', {
          view: this.view,
          table: this.table,
          fields: this.fields,
          values: { ['field_' + field.id]: new Date().toISOString().slice(0, 10) },
        })
      } catch (error) {
        notifyIf(error, 'row')
      }
    },
    parseDate(value) {
      if (!value) {
        return null
      }
      const [year, month, day] = String(value)
        .slice(0, 10)
        .split('-')
        .map(Number)
      if (!year || !month || !day) {
        return null
      }
      return Date.UTC(year, month - 1, day)
    },
    getRowStart(row) {
      return this.parseDate(row[`field_${this.startDateField.id}`])
    },
    getRowEnd(row) {
      if (!this.endDateField) {
        return null
      }
      return this.parseDate(row[`field_${this.endDateField.id}`])
    },
    getPrimaryValue(row) {
      if (!this.primaryField) {
        return ''
      }
      const value = row[`field_${this.primaryField.id}`]
      if (value === null || value === undefined) {
        return ''
      }
      if (typeof value === 'object') {
        return value.value ?? ''
      }
      return String(value)
    },
    editRow(row) {
      if (!this.canShowRowModal) {
        return
      }
      const rowClone = populateRow(clone(row))
      this.$refs.rowEditModal.show(row.id, rowClone)
      this.$emit('selected-row', row)
    },
    async updateValue({ field, row, value, oldValue }) {
      try {
        await this.$store.dispatch(
          this.storePrefix + 'view/timeline/updateRowValue',
          {
            table: this.table,
            view: this.view,
            fields: this.fields,
            row,
            field,
            value,
            oldValue,
          }
        )
      } catch (error) {
        notifyIf(error, 'field')
      }
    },
    refreshRow(row) {
      this.$store
        .dispatch(this.storePrefix + 'view/timeline/refreshRowFromBackend', {
          table: this.table,
          row,
        })
        .catch((error) => notifyIf(error, 'row'))
    },
  },
}
</script>

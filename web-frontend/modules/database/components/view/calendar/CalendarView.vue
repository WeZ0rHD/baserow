<template>
  <div class="calendar-view">
    <div class="calendar-view__header">
      <div class="calendar-view__title">{{ monthLabel }}</div>
      <div class="calendar-view__navigation">
        <a
          v-if="!readOnly && dateField"
          class="calendar-view__navigation-button"
          @click="createRow"
        >
          {{ $t('calendarView.addRow') }}
        </a>
        <a class="calendar-view__navigation-button" @click="previousMonth">
          <i class="iconoir-nav-arrow-left"></i>
        </a>
        <a class="calendar-view__navigation-button" @click="goToToday">
          {{ $t('calendarView.today') }}
        </a>
        <a class="calendar-view__navigation-button" @click="nextMonth">
          <i class="iconoir-nav-arrow-right"></i>
        </a>
      </div>
    </div>
    <div class="calendar-view__weekdays">
      <div
        v-for="day in weekdayNames"
        :key="day"
        class="calendar-view__weekday"
      >
        {{ day }}
      </div>
    </div>
    <div class="calendar-view__weeks">
      <div v-for="(week, index) in weeks" :key="index" class="calendar-view__week">
        <div
          v-for="day in week"
          :key="day.key"
          class="calendar-view__day"
          :class="{
            'calendar-view__day--outside': !day.inMonth,
            'calendar-view__day--today': day.isToday,
          }"
        >
          <div class="calendar-view__day-number">{{ day.dayNumber }}</div>
          <div class="calendar-view__rows">
            <div
              v-for="row in day.rows"
              :key="row.id"
              class="calendar-view__row"
              @click="editRow(row)"
            >
              {{ getPrimaryValue(row) }}
            </div>
          </div>
        </div>
      </div>
    </div>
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
import { populateRow } from '@baserow/modules/database/store/view/calendar'
import { clone } from '@baserow/modules/core/utils/object'

export default {
  name: 'CalendarView',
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
  data() {
    return {
      currentDate: new Date(),
    }
  },
  computed: {
    locale() {
      return (this.$i18n && this.$i18n.locale) || 'en'
    },
    rows() {
      return this.$store.getters[this.storePrefix + 'view/calendar/getRows'].filter(
        (row) => row !== null
      )
    },
    primaryField() {
      return this.fields.find((field) => field.primary) || this.fields[0]
    },
    dateField() {
      const configured = this.fields.find(
        (field) => field.id === this.view.date_field
      )
      if (configured && configured.type === 'date') {
        return configured
      }
      return null
    },
    canShowRowModal() {
      return this.$registry.get('view', this.view.type).canShowRowModal()
    },
    monthLabel() {
      return new Intl.DateTimeFormat(this.locale, {
        month: 'long',
        year: 'numeric',
      }).format(this.currentDate)
    },
    weekdayNames() {
      const formatter = new Intl.DateTimeFormat(this.locale, {
        weekday: 'short',
      })
      // Weeks start on Monday.
      const base = new Date(Date.UTC(2024, 0, 1)) // 2024-01-01 is a Monday
      return [...Array(7)].map((_, index) => {
        const date = new Date(base)
        date.setUTCDate(base.getUTCDate() + index)
        return formatter.format(date)
      })
    },
    rowsByDay() {
      const map = {}
      const field = this.dateField
      if (!field) {
        return map
      }
      this.rows.forEach((row) => {
        const value = row[`field_${field.id}`]
        if (!value) {
          return
        }
        const key = String(value).slice(0, 10)
        if (!map[key]) {
          map[key] = []
        }
        map[key].push(row)
      })
      return map
    },
    weeks() {
      const year = this.currentDate.getFullYear()
      const month = this.currentDate.getMonth()
      const firstOfMonth = new Date(year, month, 1)
      // Monday-based offset: getDay() is 0 (Sunday) to 6 (Saturday).
      const offset = (firstOfMonth.getDay() + 6) % 7
      const start = new Date(year, month, 1 - offset)
      const today = new Date()
      const weeks = []
      for (let w = 0; w < 6; w++) {
        const week = []
        for (let d = 0; d < 7; d++) {
          const date = new Date(
            start.getFullYear(),
            start.getMonth(),
            start.getDate() + w * 7 + d
          )
          const key = this.dateKey(date)
          week.push({
            key,
            dayNumber: date.getDate(),
            inMonth: date.getMonth() === month,
            isToday: this.dateKey(today) === key,
            rows: this.rowsByDay[key] || [],
          })
        }
        weeks.push(week)
      }
      return weeks
    },
  },
  methods: {
    async createRow() {
      const field = this.dateField
      if (!field) {
        return
      }
      try {
        await this.$store.dispatch(this.storePrefix + 'view/calendar/createNewRow', {
          view: this.view,
          table: this.table,
          fields: this.fields,
          values: { ['field_' + field.id]: this.dateKey(new Date()) },
        })
      } catch (error) {
        notifyIf(error, 'row')
      }
    },
    dateKey(date) {
      const pad = (value) => String(value).padStart(2, '0')
      return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
        date.getDate()
      )}`
    },
    previousMonth() {
      this.currentDate = new Date(
        this.currentDate.getFullYear(),
        this.currentDate.getMonth() - 1,
        1
      )
    },
    nextMonth() {
      this.currentDate = new Date(
        this.currentDate.getFullYear(),
        this.currentDate.getMonth() + 1,
        1
      )
    },
    goToToday() {
      this.currentDate = new Date()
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
          this.storePrefix + 'view/calendar/updateRowValue',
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
        .dispatch(this.storePrefix + 'view/calendar/refreshRowFromBackend', {
          table: this.table,
          row,
        })
        .catch((error) => notifyIf(error, 'row'))
    },
  },
}
</script>

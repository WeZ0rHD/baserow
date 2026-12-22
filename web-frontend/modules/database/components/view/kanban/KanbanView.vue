<template>
  <div class="kanban-view">
    <div class="kanban-view__columns">
      <div
        v-for="column in columns"
        :key="column.id"
        class="kanban-view__column"
        :class="{ 'kanban-view__column--drop': dragOverColumn === column.id }"
        @dragover.prevent="dragOverColumn = column.id"
        @dragleave="dragOverColumn = null"
        @drop.prevent="onDrop($event, column)"
      >
        <div class="kanban-view__column-header">
          <span
            v-if="column.color"
            class="kanban-view__column-color"
            :class="'background-color--' + column.color"
          ></span>
          <span class="kanban-view__column-name">
            {{ column.name || $t('kanbanView.noValue') }}
          </span>
          <span class="kanban-view__column-count">{{ column.rows.length }}</span>
          <a v-if="!readOnly && singleSelectField" class="kanban-view__add" :title="$t('kanbanView.addRow')" @click.stop="createRow(column)">
            <i class="iconoir-plus"></i>
          </a>
        </div>
        <div class="kanban-view__cards">
          <div
            v-for="row in column.rows"
            :key="row.id"
            class="kanban-view__card"
            :draggable="!readOnly"
            @dragstart="onDragStart($event, row)"
            @dragend="draggingRow = null"
            @click="editRow(row)"
          >
            <div class="kanban-view__card-title">{{ getPrimaryValue(row) }}</div>
            <div
              v-for="field in extraCardFields"
              :key="field.id"
              class="kanban-view__card-field"
            >
              {{ getFieldValue(row, field) }}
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
import { populateRow } from '@baserow/modules/database/store/view/kanban'
import {
  filterVisibleFieldsFunction,
  sortFieldsByOrderAndIdFunction,
} from '@baserow/modules/database/utils/view'
import { clone } from '@baserow/modules/core/utils/object'

export default {
  name: 'KanbanView',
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
      draggingRow: null,
      dragOverColumn: null,
    }
  },
  computed: {
    rows() {
      return this.$store.getters[this.storePrefix + 'view/kanban/getRows'].filter(
        (row) => row !== null
      )
    },
    primaryField() {
      return this.fields.find((field) => field.primary) || this.fields[0]
    },
    singleSelectField() {
      const configured = this.fields.find(
        (field) => field.id === this.view.single_select_field
      )
      if (configured && configured.type === 'single_select') {
        return configured
      }
      return null
    },
    fieldOptions() {
      return this.$store.getters[
        this.storePrefix + 'view/kanban/getAllFieldOptions'
      ]
    },
    cardFields() {
      const fieldOptions = this.fieldOptions
      return this.fields
        .filter(filterVisibleFieldsFunction(fieldOptions))
        .sort(sortFieldsByOrderAndIdFunction(fieldOptions))
    },
    extraCardFields() {
      return this.cardFields.filter(
        (field) =>
          !field.primary &&
          field.id !== (this.singleSelectField && this.singleSelectField.id)
      )
    },
    canShowRowModal() {
      return this.$registry.get('view', this.view.type).canShowRowModal()
    },
    columns() {
      const rows = this.rows
      const singleSelect = this.singleSelectField

      if (!singleSelect) {
        return [{ id: 'all', name: '', optionId: null, rows }]
      }

      const options = [...(singleSelect.select_options || [])].sort(
        (a, b) => a.order - b.order
      )
      const columns = options.map((option) => ({
        id: `option-${option.id}`,
        name: option.value,
        color: option.color,
        optionId: option.id,
        rows: [],
      }))
      columns.push({ id: 'empty', name: '', color: null, optionId: null, rows: [] })

      rows.forEach((row) => {
        const value = row[`field_${singleSelect.id}`]
        const column = columns.find(
          (column) => value && column.optionId === value.id
        )
        if (column) {
          column.rows.push(row)
        } else {
          columns[columns.length - 1].rows.push(row)
        }
      })

      return columns
    },
  },
  methods: {
    async createRow(column) {
      const field = this.singleSelectField
      if (!field) {
        return
      }
      const option = field.select_options.find(
        (selectOption) => selectOption.id === column.optionId
      )
      try {
        await this.$store.dispatch(this.storePrefix + 'view/kanban/createNewRow', {
          view: this.view,
          table: this.table,
          fields: this.fields,
          values: option ? { ['field_' + field.id]: option } : {},
        })
      } catch (error) {
        notifyIf(error, 'row')
      }
    },
    getPrimaryValue(row) {
      if (!this.primaryField) {
        return ''
      }
      return this.stringifyValue(row[`field_${this.primaryField.id}`])
    },
    getFieldValue(row, field) {
      return this.stringifyValue(row[`field_${field.id}`])
    },
    stringifyValue(value) {
      if (value === null || value === undefined) {
        return ''
      }
      if (Array.isArray(value)) {
        return value.map((item) => this.stringifyValue(item)).join(', ')
      }
      if (typeof value === 'object') {
        return value.value ?? ''
      }
      return String(value)
    },
    onDragStart(event, row) {
      if (this.readOnly) {
        event.preventDefault()
        return
      }
      this.draggingRow = row
      event.dataTransfer.effectAllowed = 'move'
      event.dataTransfer.setData('text/plain', String(row.id))
    },
    async onDrop(event, column) {
      this.dragOverColumn = null
      const row = this.draggingRow
      this.draggingRow = null

      const field = this.singleSelectField
      if (!row || !field) {
        return
      }

      const oldValue = row[`field_${field.id}`]
      const oldOptionId = oldValue ? oldValue.id : null
      if (oldOptionId === column.optionId) {
        return
      }

      const option =
        column.optionId === null
          ? null
          : field.select_options.find(
              (selectOption) => selectOption.id === column.optionId
            )

      try {
        await this.$store.dispatch(
          this.storePrefix + 'view/kanban/updateRowValue',
          {
            table: this.table,
            view: this.view,
            row,
            field,
            fields: this.fields,
            value: option,
            oldValue: oldValue || null,
          }
        )
      } catch (error) {
        notifyIf(error, 'row')
      }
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
          this.storePrefix + 'view/kanban/updateRowValue',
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
        .dispatch(this.storePrefix + 'view/kanban/refreshRowFromBackend', {
          table: this.table,
          row,
        })
        .catch((error) => notifyIf(error, 'row'))
    },
  },
}
</script>

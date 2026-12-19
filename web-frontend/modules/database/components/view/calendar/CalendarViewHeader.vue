<template>
  <ul v-if="!tableLoading" class="header__filter header__filter--full-width">
    <li class="header__filter-item">
      <span class="header__filter-name">{{ $t('calendarViewHeader.dateField') }}</span>
      <select
        v-model="dateFieldValue"
        class="header__select"
        :disabled="readOnly"
      >
        <option value="">-</option>
        <option v-for="field in dateFields" :key="field.id" :value="field.id">
          {{ field.name }}
        </option>
      </select>
    </li>
    <li class="header__filter-item header__filter-item--full-width">
      <ViewSearch
        :view="view"
        :fields="fields"
        :store-prefix="storePrefix"
        :always-hide-rows-not-matching-search="true"
        @refresh="$emit('refresh', $event)"
      ></ViewSearch>
    </li>
  </ul>
</template>

<script>
import { mapState } from 'vuex'

import { notifyIf } from '@baserow/modules/core/utils/error'
import ViewSearch from '@baserow/modules/database/components/view/ViewSearch'

export default {
  name: 'CalendarViewHeader',
  components: { ViewSearch },
  props: {
    database: {
      type: Object,
      required: true,
    },
    table: {
      type: Object,
      required: true,
    },
    view: {
      type: Object,
      required: true,
    },
    fields: {
      type: Array,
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
  emits: ['refresh'],
  computed: {
    ...mapState({
      tableLoading: (state) => state.table.loading,
    }),
    dateFields() {
      return this.fields.filter((field) => field.type === 'date')
    },
    dateFieldValue: {
      get() {
        return this.view.date_field || ''
      },
      set(value) {
        this.updateDateField(value)
      },
    },
  },
  methods: {
    async updateDateField(value) {
      try {
        await this.$store.dispatch('view/update', {
          view: this.view,
          values: { date_field: value === '' ? null : parseInt(value) },
        })
      } catch (error) {
        notifyIf(error, 'view')
      }
    },
  },
}
</script>

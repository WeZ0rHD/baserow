<template>
  <ul v-if="!tableLoading" class="header__filter header__filter--full-width">
    <li class="header__filter-item">
      <span class="header__filter-name">{{
        $t('timelineViewHeader.startDateField')
      }}</span>
      <select
        v-model="startFieldValue"
        class="header__select"
        :disabled="readOnly"
      >
        <option value="">-</option>
        <option v-for="field in dateFields" :key="field.id" :value="field.id">
          {{ field.name }}
        </option>
      </select>
    </li>
    <li class="header__filter-item">
      <span class="header__filter-name">{{
        $t('timelineViewHeader.endDateField')
      }}</span>
      <select
        v-model="endFieldValue"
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
  name: 'TimelineViewHeader',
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
    startFieldValue: {
      get() {
        return this.view.start_date_field || ''
      },
      set(value) {
        this.updateStartField(value)
      },
    },
    endFieldValue: {
      get() {
        return this.view.end_date_field || ''
      },
      set(value) {
        this.updateEndField(value)
      },
    },
  },
  methods: {
    async updateStartField(value) {
      try {
        await this.$store.dispatch('view/update', {
          view: this.view,
          values: { start_date_field: value === '' ? null : parseInt(value) },
        })
      } catch (error) {
        notifyIf(error, 'view')
      }
    },
    async updateEndField(value) {
      try {
        await this.$store.dispatch('view/update', {
          view: this.view,
          values: { end_date_field: value === '' ? null : parseInt(value) },
        })
      } catch (error) {
        notifyIf(error, 'view')
      }
    },
  },
}
</script>

<template>
  <li class="header__filter-item">
    <a
      ref="contextLink"
      class="header__filter-link"
      :class="{ 'active active--primary': filters.length > 0 }"
      @click="openContext"
    >
      <i class="header__filter-icon iconoir-filter"></i>
      <span class="header__filter-name">
        {{ $t('dashboardFilters.filters') }}
        <template v-if="filters.length">({{ filters.length }})</template>
      </span>
    </a>
    <Context ref="context" max-height-if-outside-viewport>
      <div class="dashboard-filters">
        <div v-if="filters.length" class="dashboard-filters__list">
          <div
            v-for="(filter, index) in filters"
            :key="index"
            class="dashboard-filters__chip"
          >
            <span class="dashboard-filters__chip-label">{{
              filterLabel(filter)
            }}</span>
            <a
              class="dashboard-filters__remove"
              @click="removeFilter(index)"
            >
              <i class="iconoir-cancel"></i>
            </a>
          </div>
        </div>
        <div class="dashboard-filters__form">
          <FormGroup
            small-label
            :label="$t('dashboardFilters.field')"
            required
            class="margin-bottom-1"
          >
            <Dropdown v-model="selectedFieldId" :show-search="true">
              <DropdownItem
                v-for="field in availableFields"
                :key="field.id"
                :name="field.name"
                :value="field.id"
              ></DropdownItem>
            </Dropdown>
          </FormGroup>
          <FormGroup
            v-if="selectedFieldId"
            small-label
            :label="$t('dashboardFilters.type')"
            required
            class="margin-bottom-1"
          >
            <Dropdown v-model="selectedFilterType">
              <DropdownItem
                v-for="type in availableFilterTypes"
                :key="type.getType()"
                :name="type.getName()"
                :value="type.getType()"
              ></DropdownItem>
            </Dropdown>
          </FormGroup>
          <FormGroup
            v-if="selectedFilterType && isValueRequired"
            small-label
            :label="$t('dashboardFilters.value')"
            class="margin-bottom-1"
          >
            <FormInput
              v-model="filterValue"
              :placeholder="$t('dashboardFilters.valuePlaceholder')"
            ></FormInput>
          </FormGroup>
          <Button
            type="primary"
            size="small"
            :disabled="!canAdd"
            @click="addFilter"
          >
            {{ $t('dashboardFilters.add') }}
          </Button>
        </div>
      </div>
    </Context>
  </li>
</template>

<script>
import FieldService from '@baserow/modules/database/services/field'

export default {
  name: 'DashboardFiltersContext',
  props: {
    storePrefix: {
      type: String,
      required: false,
      default: '',
    },
  },
  data() {
    return {
      fieldsByTable: {},
      selectedFieldId: null,
      selectedFilterType: null,
      filterValue: '',
    }
  },
  computed: {
    filters() {
      return this.$store.getters[
        `${this.storePrefix}dashboardApplication/getAdhocFilters`
      ]
    },
    tableIds() {
      const dataSources =
        this.$store.state[`${this.storePrefix}dashboardApplication`]
          .dataSources
      return [
        ...new Set(
          dataSources.map((dataSource) => dataSource.table_id).filter(Boolean)
        ),
      ]
    },
    availableFields() {
      return this.tableIds
        .flatMap((tableId) => this.fieldsByTable[tableId] || [])
        .filter((field) => field.type !== undefined)
    },
    selectedField() {
      return (
        this.availableFields.find((field) => field.id === this.selectedFieldId) ||
        null
      )
    },
    availableFilterTypes() {
      if (!this.selectedField) {
        return []
      }
      return Object.values(this.$registry.getAll('viewFilter')).filter((type) =>
        type.fieldIsCompatible(this.selectedField)
      )
    },
    isValueRequired() {
      return !['empty', 'not_empty'].includes(this.selectedFilterType)
    },
    canAdd() {
      return (
        this.selectedFieldId !== null &&
        this.selectedFilterType !== null &&
        (!this.isValueRequired || this.filterValue !== '')
      )
    },
  },
  watch: {
    selectedFieldId() {
      this.selectedFilterType = null
      this.filterValue = ''
    },
  },
  methods: {
    async openContext() {
      if (Object.keys(this.fieldsByTable).length === 0) {
        try {
          for (const tableId of this.tableIds) {
            const { data } = await FieldService(this.$client).fetchAll(tableId)
            this.fieldsByTable[tableId] = data
          }
        } catch (error) {
          // The filter form simply stays empty if the fields can't be loaded.
        }
      }
      this.$refs.context.toggle(this.$refs.contextLink, 'bottom', 'left', 4)
    },
    filterLabel(filter) {
      const field = this.availableFields.find((f) => f.id === filter.field_id)
      const type = this.$registry.getAll('viewFilter')[filter.type]
      return `${field ? field.name : filter.field_id} ${
        type ? type.getName() : filter.type
      } ${filter.value ?? ''}`.trim()
    },
    addFilter() {
      const filters = [
        ...this.filters,
        {
          field_id: this.selectedFieldId,
          type: this.selectedFilterType,
          value: this.isValueRequired ? this.filterValue : '',
        },
      ]
      this.$store.dispatch(
        `${this.storePrefix}dashboardApplication/setAdhocFilters`,
        filters
      )
      this.selectedFilterType = null
      this.filterValue = ''
    },
    removeFilter(index) {
      const filters = this.filters.filter((_, i) => i !== index)
      this.$store.dispatch(
        `${this.storePrefix}dashboardApplication/setAdhocFilters`,
        filters
      )
    },
  },
}
</script>

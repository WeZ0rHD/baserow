import bufferedRows from '@baserow/modules/database/store/view/bufferedRows'
import CalendarService from '@baserow/modules/database/services/view/calendar'
import { getRowMetadata } from '@baserow/modules/database/utils/row'

export function populateRow(row, metadata = {}) {
  row._ = {
    metadata: getRowMetadata(row, metadata),
    dragging: false,
  }
  return row
}

const calendarBufferedRows = bufferedRows({
  service: CalendarService,
  customPopulateRow: populateRow,
})

export const state = () => ({
  ...calendarBufferedRows.state(),
})

export const mutations = {
  ...calendarBufferedRows.mutations,
}

export const actions = {
  ...calendarBufferedRows.actions,
  async fetchInitial(
    { dispatch },
    { viewId, fields, adhocFiltering, adhocSorting }
  ) {
    await dispatch('fetchInitialRows', {
      viewId,
      fields,
      initialRowArguments: { includeFieldOptions: false },
      adhocFiltering,
      adhocSorting,
    })
  },
}

export const getters = {
  ...calendarBufferedRows.getters,
}

export default {
  namespaced: true,
  state,
  getters,
  actions,
  mutations,
}

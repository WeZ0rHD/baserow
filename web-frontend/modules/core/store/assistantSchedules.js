import AssistantService from '@baserow/modules/core/services/assistant'

export const state = () => ({
  schedules: [],
  loading: false,
  saving: false,
})

export const mutations = {
  SET_SCHEDULES(state, schedules) {
    state.schedules = Array.isArray(schedules) ? schedules : []
  },
  UPSERT_SCHEDULE(state, schedule) {
    const index = state.schedules.findIndex(({ id }) => id === schedule.id)
    if (index === -1) {
      state.schedules.unshift(schedule)
    } else {
      state.schedules.splice(index, 1, schedule)
    }
  },
  REMOVE_SCHEDULE(state, scheduleId) {
    state.schedules = state.schedules.filter(({ id }) => id !== scheduleId)
  },
  SET_LOADING(state, value) {
    state.loading = value
  },
  SET_SAVING(state, value) {
    state.saving = value
  },
  RESET(state) {
    state.schedules = []
    state.loading = false
    state.saving = false
  },
}

export const actions = {
  async fetchSchedules({ commit }, { workspace }) {
    commit('SET_LOADING', true)
    try {
      const { data } = await AssistantService(this.$client).fetchSchedules(
        workspace.id
      )
      commit('SET_SCHEDULES', data)
    } finally {
      commit('SET_LOADING', false)
    }
  },
  async createSchedule({ commit }, { workspace, payload }) {
    commit('SET_SAVING', true)
    try {
      const { data } = await AssistantService(this.$client).createSchedule(
        workspace.id,
        payload
      )
      commit('UPSERT_SCHEDULE', data)
      return data
    } finally {
      commit('SET_SAVING', false)
    }
  },
  async updateSchedule({ commit }, { scheduleId, payload }) {
    commit('SET_SAVING', true)
    try {
      const { data } = await AssistantService(this.$client).updateSchedule(
        scheduleId,
        payload
      )
      commit('UPSERT_SCHEDULE', data)
      return data
    } finally {
      commit('SET_SAVING', false)
    }
  },
  async runSchedule({ commit }, { scheduleId }) {
    const { data } = await AssistantService(this.$client).runSchedule(
      scheduleId
    )
    commit('UPSERT_SCHEDULE', data)
    return data
  },
  async deleteSchedule({ commit }, { scheduleId }) {
    await AssistantService(this.$client).deleteSchedule(scheduleId)
    commit('REMOVE_SCHEDULE', scheduleId)
  },
  reset({ commit }) {
    commit('RESET')
  },
}

export const getters = {
  schedules: (state) => state.schedules,
  isLoading: (state) => state.loading,
  isSaving: (state) => state.saving,
}

export default {
  namespaced: true,
  state,
  getters,
  actions,
  mutations,
}

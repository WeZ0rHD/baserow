import AssistantService, {
  extractFilenameFromDisposition,
  triggerBlobDownload,
} from '@baserow/modules/core/services/assistant'

const emptyTotals = () => ({
  requests: 0,
  prompt_tokens: 0,
  completion_tokens: 0,
  total_tokens: 0,
})

const emptyUsage = () => ({
  totals: emptyTotals(),
  by_model: [],
  recent: [],
})

export const state = () => ({
  usage: emptyUsage(),
  loading: false,
  exporting: false,
})

export const mutations = {
  SET_USAGE(state, usage) {
    const data = usage || {}
    state.usage = {
      totals: { ...emptyTotals(), ...(data.totals || {}) },
      by_model: Array.isArray(data.by_model) ? data.by_model : [],
      recent: Array.isArray(data.recent) ? data.recent : [],
    }
  },
  SET_LOADING(state, value) {
    state.loading = value
  },
  SET_EXPORTING(state, value) {
    state.exporting = value
  },
  RESET(state) {
    state.usage = emptyUsage()
    state.loading = false
    state.exporting = false
  },
}

export const actions = {
  async fetchUsage({ commit }, { workspace }) {
    commit('SET_LOADING', true)
    try {
      const { data } = await AssistantService(this.$client).fetchUsage(
        workspace.id
      )
      commit('SET_USAGE', data)
    } finally {
      commit('SET_LOADING', false)
    }
  },
  async exportChat({ commit }, { chatUuid, format }) {
    commit('SET_EXPORTING', true)
    try {
      const response = await AssistantService(this.$client).exportChat(
        chatUuid,
        format
      )
      const extension = format === 'md' ? 'md' : 'json'
      const fallback = `kuma-chat-${chatUuid}.${extension}`
      const filename = extractFilenameFromDisposition(
        response.headers?.['content-disposition'],
        fallback
      )
      triggerBlobDownload(response.data, filename)
      return filename
    } finally {
      commit('SET_EXPORTING', false)
    }
  },
  async exportWorkspace({ commit }, { workspace }) {
    commit('SET_EXPORTING', true)
    try {
      const response = await AssistantService(this.$client).exportWorkspace(
        workspace.id
      )
      const fallback = `kuma-workspace-${workspace.id}-export.json`
      const filename = extractFilenameFromDisposition(
        response.headers?.['content-disposition'],
        fallback
      )
      triggerBlobDownload(response.data, filename)
      return filename
    } finally {
      commit('SET_EXPORTING', false)
    }
  },
  reset({ commit }) {
    commit('RESET')
  },
}

export const getters = {
  usage: (state) => state.usage,
  totals: (state) => state.usage.totals,
  byModel: (state) => state.usage.by_model,
  recent: (state) => state.usage.recent,
  isLoading: (state) => state.loading,
  isExporting: (state) => state.exporting,
}

export default {
  namespaced: true,
  state,
  getters,
  actions,
  mutations,
}

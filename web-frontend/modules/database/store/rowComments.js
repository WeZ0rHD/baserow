import RowCommentService from '@baserow/modules/database/services/rowComment'

export const state = () => ({
  items: [],
  loading: false,
  loaded: false,
})

export const mutations = {
  SET_ITEMS(state, items) {
    state.items = items
  },
  ADD_ITEM(state, item) {
    state.items.push(item)
  },
  UPDATE_ITEM(state, item) {
    const index = state.items.findIndex((existing) => existing.id === item.id)
    if (index !== -1) {
      state.items.splice(index, 1, item)
    }
  },
  DELETE_ITEM(state, id) {
    state.items = state.items.filter((existing) => existing.id !== id)
  },
  SET_LOADING(state, value) {
    state.loading = value
  },
  SET_LOADED(state, value) {
    state.loaded = value
  },
}

export const actions = {
  async fetchAll({ commit }, { tableId, rowId }) {
    const { $client } = this
    commit('SET_LOADING', true)
    try {
      const { data } = await RowCommentService($client).fetchAll(tableId, rowId)
      commit('SET_ITEMS', data)
      commit('SET_LOADED', true)
      return data
    } finally {
      commit('SET_LOADING', false)
    }
  },
  async create({ commit }, { tableId, rowId, message, mentionedUserIds }) {
    const { $client } = this
    const { data } = await RowCommentService($client).create(
      tableId,
      rowId,
      message,
      mentionedUserIds
    )
    commit('ADD_ITEM', data)
    return data
  },
  async update({ commit }, { tableId, rowId, commentId, message }) {
    const { $client } = this
    const { data } = await RowCommentService($client).update(
      tableId,
      rowId,
      commentId,
      message
    )
    commit('UPDATE_ITEM', data)
    return data
  },
  async delete({ commit }, { tableId, rowId, commentId }) {
    const { $client } = this
    await RowCommentService($client).delete(tableId, rowId, commentId)
    commit('DELETE_ITEM', commentId)
  },
}

export const getters = {
  getItems(state) {
    return state.items
  },
  getLoading(state) {
    return state.loading
  },
  getLoaded(state) {
    return state.loaded
  },
}

export default {
  namespaced: true,
  state,
  getters,
  actions,
  mutations,
}

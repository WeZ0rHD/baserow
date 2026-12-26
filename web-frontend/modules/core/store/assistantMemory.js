import AssistantService from '@baserow/modules/core/services/assistant'

export const state = () => ({
  memories: [],
  documents: [],
  loadingMemories: false,
  loadingDocuments: false,
  addingMemory: false,
  uploadingDocument: false,
})

export const mutations = {
  SET_MEMORIES(state, memories) {
    state.memories = Array.isArray(memories) ? memories : []
  },
  ADD_MEMORY(state, memory) {
    state.memories.unshift(memory)
  },
  REMOVE_MEMORY(state, memoryId) {
    state.memories = state.memories.filter(({ id }) => id !== memoryId)
  },
  SET_DOCUMENTS(state, documents) {
    state.documents = Array.isArray(documents) ? documents : []
  },
  ADD_DOCUMENT(state, document) {
    state.documents.unshift(document)
  },
  REMOVE_DOCUMENT(state, documentId) {
    state.documents = state.documents.filter(({ id }) => id !== documentId)
  },
  SET_LOADING_MEMORIES(state, value) {
    state.loadingMemories = value
  },
  SET_LOADING_DOCUMENTS(state, value) {
    state.loadingDocuments = value
  },
  SET_ADDING_MEMORY(state, value) {
    state.addingMemory = value
  },
  SET_UPLOADING_DOCUMENT(state, value) {
    state.uploadingDocument = value
  },
  RESET(state) {
    state.memories = []
    state.documents = []
    state.loadingMemories = false
    state.loadingDocuments = false
    state.addingMemory = false
    state.uploadingDocument = false
  },
}

export const actions = {
  async fetchMemories({ commit }, { workspace }) {
    commit('SET_LOADING_MEMORIES', true)
    try {
      const { data } = await AssistantService(this.$client).fetchMemory(
        workspace.id
      )
      commit('SET_MEMORIES', data)
    } finally {
      commit('SET_LOADING_MEMORIES', false)
    }
  },
  async addMemory({ commit }, { workspace, content }) {
    commit('SET_ADDING_MEMORY', true)
    try {
      const { data } = await AssistantService(this.$client).createMemory(
        workspace.id,
        content
      )
      commit('ADD_MEMORY', data)
      return data
    } finally {
      commit('SET_ADDING_MEMORY', false)
    }
  },
  async deleteMemory({ commit }, { memoryId }) {
    await AssistantService(this.$client).deleteMemory(memoryId)
    commit('REMOVE_MEMORY', memoryId)
  },
  async fetchDocuments({ commit }, { workspace }) {
    commit('SET_LOADING_DOCUMENTS', true)
    try {
      const { data } = await AssistantService(this.$client).fetchDocuments(
        workspace.id
      )
      commit('SET_DOCUMENTS', data)
    } finally {
      commit('SET_LOADING_DOCUMENTS', false)
    }
  },
  async uploadDocument({ commit }, { workspace, file }) {
    commit('SET_UPLOADING_DOCUMENT', true)
    try {
      const { data } = await AssistantService(this.$client).uploadDocument(
        workspace.id,
        file
      )
      commit('ADD_DOCUMENT', data)
      return data
    } finally {
      commit('SET_UPLOADING_DOCUMENT', false)
    }
  },
  async deleteDocument({ commit }, { documentId }) {
    await AssistantService(this.$client).deleteDocument(documentId)
    commit('REMOVE_DOCUMENT', documentId)
  },
  reset({ commit }) {
    commit('RESET')
  },
}

export const getters = {
  memories: (state) => state.memories,
  documents: (state) => state.documents,
  isLoadingMemories: (state) => state.loadingMemories,
  isLoadingDocuments: (state) => state.loadingDocuments,
  isAddingMemory: (state) => state.addingMemory,
  isUploadingDocument: (state) => state.uploadingDocument,
}

export default {
  namespaced: true,
  state,
  getters,
  actions,
  mutations,
}

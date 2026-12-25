import AssistantService from '@baserow/modules/core/services/assistant'

export const state = () => ({
  chats: [],
  currentChat: null,
  messages: [],
  loadingChats: false,
  loadingMessages: false,
  sending: false,
})

export const mutations = {
  SET_CHATS(state, chats) {
    state.chats = chats
  },
  SET_CURRENT_CHAT(state, chat) {
    state.currentChat = chat
  },
  SET_MESSAGES(state, messages) {
    state.messages = messages
  },
  APPEND_MESSAGES(state, messages) {
    state.messages = [...state.messages, ...messages]
  },
  UPSERT_CHAT(state, chat) {
    const index = state.chats.findIndex(({ uuid }) => uuid === chat.uuid)
    if (index === -1) {
      state.chats.unshift(chat)
    } else {
      state.chats.splice(index, 1, chat)
    }
  },
  REMOVE_CHAT(state, chatUuid) {
    state.chats = state.chats.filter(({ uuid }) => uuid !== chatUuid)
    if (state.currentChat?.uuid === chatUuid) {
      state.currentChat = null
      state.messages = []
    }
  },
  SET_LOADING_CHATS(state, value) {
    state.loadingChats = value
  },
  SET_LOADING_MESSAGES(state, value) {
    state.loadingMessages = value
  },
  SET_SENDING(state, value) {
    state.sending = value
  },
  RESET(state) {
    state.chats = []
    state.currentChat = null
    state.messages = []
  },
}

export const actions = {
  async fetchChats({ commit }, { workspace }) {
    commit('SET_LOADING_CHATS', true)
    try {
      const { data } = await AssistantService(this.$client).fetchAll(
        workspace.id
      )
      commit('SET_CHATS', data)
    } finally {
      commit('SET_LOADING_CHATS', false)
    }
  },
  async selectChat({ commit, state }, { chat }) {
    if (state.currentChat?.uuid === chat.uuid) {
      return
    }
    commit('SET_LOADING_MESSAGES', true)
    try {
      const { data } = await AssistantService(this.$client).fetchMessages(
        chat.uuid
      )
      commit('SET_CURRENT_CHAT', data.chat)
      commit('SET_MESSAGES', data.messages)
    } finally {
      commit('SET_LOADING_MESSAGES', false)
    }
  },
  async startNewChat({ commit }) {
    commit('SET_CURRENT_CHAT', null)
    commit('SET_MESSAGES', [])
  },
  async sendMessage({ commit, state }, { workspace, message }) {
    commit('SET_SENDING', true)
    try {
      let chat = state.currentChat
      if (!chat) {
        const { data } = await AssistantService(this.$client).create(
          workspace.id
        )
        chat = data
        commit('SET_CURRENT_CHAT', chat)
        commit('UPSERT_CHAT', chat)
      }
      const { data } = await AssistantService(this.$client).sendMessage(
        chat.uuid,
        message
      )
      commit('APPEND_MESSAGES', data.messages)
      commit('SET_CURRENT_CHAT', data.chat)
      commit('UPSERT_CHAT', data.chat)
    } finally {
      commit('SET_SENDING', false)
    }
  },
  async deleteChat({ commit }, { chatUuid }) {
    await AssistantService(this.$client).delete(chatUuid)
    commit('REMOVE_CHAT', chatUuid)
  },
  reset({ commit }) {
    commit('RESET')
  },
}

export const getters = {
  chats: (state) => state.chats,
  currentChat: (state) => state.currentChat,
  messages: (state) => state.messages,
  isSending: (state) => state.sending,
  isLoadingChats: (state) => state.loadingChats,
  isLoadingMessages: (state) => state.loadingMessages,
}

export default {
  namespaced: true,
  state,
  getters,
  actions,
  mutations,
}

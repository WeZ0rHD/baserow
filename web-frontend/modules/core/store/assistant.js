import AssistantService from '@baserow/modules/core/services/assistant'

export const state = () => ({
  chats: [],
  currentChat: null,
  messages: [],
  models: [],
  defaultModel: '',
  selectedModel: '',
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
  APPEND_STREAM_TOKEN(state, token) {
    const last = state.messages[state.messages.length - 1]
    if (last && last.streaming) {
      last.content += token
      last.toolActive = false
    }
  },
  SET_STREAM_TOOL_ACTIVE(state, active) {
    const last = state.messages[state.messages.length - 1]
    if (last && last.streaming) {
      last.toolActive = active
    }
  },
  FINALIZE_STREAM_MESSAGES(state, messages) {
    state.messages = [
      ...state.messages.slice(0, Math.max(0, state.messages.length - 2)),
      ...messages,
    ]
  },
  REMOVE_STREAM_MESSAGES(state, removeHuman) {
    const messages = [...state.messages]
    if (
      messages.length &&
      (messages[messages.length - 1].streaming ||
        String(messages[messages.length - 1].id).startsWith('temp-'))
    ) {
      messages.pop()
    }
    if (
      removeHuman &&
      messages.length &&
      String(messages[messages.length - 1].id).startsWith('temp-')
    ) {
      messages.pop()
    }
    state.messages = messages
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
  SET_MODELS(state, { models, defaultModel }) {
    state.models = models
    state.defaultModel = defaultModel
    if (!state.selectedModel || !models.includes(state.selectedModel)) {
      state.selectedModel = defaultModel || models[0] || ''
    }
  },
  SET_SELECTED_MODEL(state, model) {
    state.selectedModel = model || ''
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
  async fetchModels({ commit }, { workspace }) {
    const { data } = await AssistantService(this.$client).fetchModels(
      workspace.id
    )
    commit('SET_MODELS', {
      models: data.models || [],
      defaultModel: data.default_model || '',
    })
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
      if (data.chat.model) {
        commit('SET_SELECTED_MODEL', data.chat.model)
      }
    } finally {
      commit('SET_LOADING_MESSAGES', false)
    }
  },
  async startNewChat({ commit }) {
    commit('SET_CURRENT_CHAT', null)
    commit('SET_MESSAGES', [])
  },
  setSelectedModel({ commit }, model) {
    commit('SET_SELECTED_MODEL', model)
  },
  async sendMessageStreaming(
    { commit, state },
    { workspace, message, baseUrl, token, signal }
  ) {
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

      const stamp = Date.now()
      commit('APPEND_MESSAGES', [
        {
          id: `temp-human-${stamp}`,
          role: 'human',
          content: message,
        },
        {
          id: `temp-ai-${stamp}`,
          role: 'ai',
          content: '',
          streaming: true,
          toolActive: false,
        },
      ])

      try {
        await AssistantService(this.$client).streamMessage({
          baseUrl,
          token,
          chatUuid: chat.uuid,
          message,
          model: state.selectedModel || chat.model || null,
          signal,
          onEvent: (event) => {
            if (event.type === 'token') {
              commit('APPEND_STREAM_TOKEN', event.content || '')
            } else if (event.type === 'tool') {
              commit('SET_STREAM_TOOL_ACTIVE', event.status === 'start')
            } else if (event.type === 'done') {
              commit('FINALIZE_STREAM_MESSAGES', event.messages || [])
              commit('SET_CURRENT_CHAT', event.chat)
              commit('UPSERT_CHAT', event.chat)
              if (event.chat?.model) {
                commit('SET_SELECTED_MODEL', event.chat.model)
              }
            }
          },
        })
      } catch (error) {
        commit('REMOVE_STREAM_MESSAGES', error.assistantStage === 'pre')
        throw error
      }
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
  models: (state) => state.models,
  defaultModel: (state) => state.defaultModel,
  selectedModel: (state) => state.selectedModel,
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

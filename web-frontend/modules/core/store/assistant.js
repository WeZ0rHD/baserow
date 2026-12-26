import AssistantService from '@baserow/modules/core/services/assistant'

let activeController = null

export const state = () => ({
  chats: [],
  currentChat: null,
  messages: [],
  toolCalls: [],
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
  SET_TOOL_CALLS(state, toolCalls) {
    state.toolCalls = toolCalls || []
  },
  UPSERT_TOOL_CALL(state, toolCall) {
    const index = state.toolCalls.findIndex(({ id }) => id === toolCall.id)
    if (index === -1) {
      state.toolCalls = [...state.toolCalls, toolCall]
    } else {
      state.toolCalls.splice(index, 1, toolCall)
    }
  },
  SET_MESSAGE_FEEDBACK(state, { messageId, feedback }) {
    const message = state.messages.find(({ id }) => id === messageId)
    if (message) {
      message.feedback = feedback
    }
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
  FINALIZE_REGENERATE_MESSAGE(state, messages) {
    state.messages = [
      ...state.messages.slice(0, Math.max(0, state.messages.length - 1)),
      ...messages,
    ]
  },
  REMOVE_LAST_AI_MESSAGE(state) {
    const last = state.messages[state.messages.length - 1]
    if (last && last.role === 'ai') {
      state.messages = state.messages.slice(0, -1)
    }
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
      state.toolCalls = []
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
    state.toolCalls = []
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
      commit('SET_TOOL_CALLS', data.tool_calls || [])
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
    commit('SET_TOOL_CALLS', [])
  },
  setSelectedModel({ commit }, model) {
    commit('SET_SELECTED_MODEL', model)
  },
  async sendMessageStreaming(
    { commit, state },
    { workspace, message, baseUrl, token }
  ) {
    commit('SET_SENDING', true)
    activeController = new AbortController()
    try {
      let chat = state.currentChat
      if (!chat) {
        const { data } = await AssistantService(this.$client).create(
          workspace.id
        )
        chat = data
        commit('SET_CURRENT_CHAT', chat)
        commit('UPSERT_CHAT', chat)
        commit('SET_TOOL_CALLS', [])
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
          signal: activeController.signal,
          onEvent: (event) => {
            if (event.type === 'token') {
              commit('APPEND_STREAM_TOKEN', event.content || '')
            } else if (event.type === 'tool') {
              commit('SET_STREAM_TOOL_ACTIVE', event.status === 'start')
            } else if (event.type === 'action') {
              commit('UPSERT_TOOL_CALL', event.action)
            } else if (event.type === 'done') {
              commit('FINALIZE_STREAM_MESSAGES', event.messages || [])
              commit('SET_TOOL_CALLS', event.tool_calls || [])
              commit('SET_CURRENT_CHAT', event.chat)
              commit('UPSERT_CHAT', event.chat)
              if (event.chat?.model) {
                commit('SET_SELECTED_MODEL', event.chat.model)
              }
            }
          },
        })
      } catch (error) {
        if (error.name === 'AbortError') {
          commit('REMOVE_STREAM_MESSAGES', false)
          return
        }
        commit('REMOVE_STREAM_MESSAGES', error.assistantStage === 'pre')
        throw error
      }
    } finally {
      activeController = null
      commit('SET_SENDING', false)
    }
  },
  async regenerateLast({ commit, state }, { baseUrl, token }) {
    const chat = state.currentChat
    if (!chat) {
      return
    }
    const lastMessage = state.messages[state.messages.length - 1]
    const backup =
      lastMessage && lastMessage.role === 'ai' ? { ...lastMessage } : null
    if (backup) {
      commit('REMOVE_LAST_AI_MESSAGE')
    }
    commit('SET_SENDING', true)
    activeController = new AbortController()
    activeController._regenerateBackup = backup
    const stamp = Date.now()
    commit('APPEND_MESSAGES', [
      {
        id: `temp-ai-${stamp}`,
        role: 'ai',
        content: '',
        streaming: true,
        toolActive: false,
      },
    ])
    try {
      await AssistantService(this.$client).regenerate({
        baseUrl,
        token,
        chatUuid: chat.uuid,
        model: state.selectedModel || chat.model || null,
        signal: activeController.signal,
        onEvent: (event) => {
          if (event.type === 'token') {
            commit('APPEND_STREAM_TOKEN', event.content || '')
          } else if (event.type === 'tool') {
            commit('SET_STREAM_TOOL_ACTIVE', event.status === 'start')
          } else if (event.type === 'action') {
            commit('UPSERT_TOOL_CALL', event.action)
          } else if (event.type === 'done') {
            commit('FINALIZE_REGENERATE_MESSAGE', event.messages || [])
            commit('SET_TOOL_CALLS', event.tool_calls || [])
            commit('SET_CURRENT_CHAT', event.chat)
            commit('UPSERT_CHAT', event.chat)
            if (event.chat?.model) {
              commit('SET_SELECTED_MODEL', event.chat.model)
            }
            activeController._regenerateDone = true
          }
        },
      })
    } catch (error) {
      const wasAborted = error.name === 'AbortError'
      const done = activeController?._regenerateDone
      if (!done) {
        commit('REMOVE_STREAM_MESSAGES', false)
        if (activeController?._regenerateBackup) {
          commit('APPEND_MESSAGES', [activeController._regenerateBackup])
        }
      }
      if (!wasAborted) {
        throw error
      }
    } finally {
      activeController = null
      commit('SET_SENDING', false)
    }
  },
  async cancelStreaming({ state }) {
    const chat = state.currentChat
    if (chat && state.sending) {
      try {
        await AssistantService(this.$client).cancel(chat.uuid)
      } catch (e) {
        // The stream may already be finished; ignore cancellation errors.
      }
    }
    if (activeController) {
      activeController.abort()
    }
  },
  async confirmAction({ commit, state }, { actionId }) {
    const { data } = await AssistantService(this.$client).confirmAction(
      state.currentChat.uuid,
      actionId
    )
    commit('UPSERT_TOOL_CALL', data)
    return data
  },
  async rejectAction({ commit, state }, { actionId }) {
    const { data } = await AssistantService(this.$client).rejectAction(
      state.currentChat.uuid,
      actionId
    )
    commit('UPSERT_TOOL_CALL', data)
    return data
  },
  async undoAction({ commit, state }, { actionId }) {
    const { data } = await AssistantService(this.$client).undoAction(
      state.currentChat.uuid,
      actionId
    )
    commit('UPSERT_TOOL_CALL', data)
    return data
  },
  async setFeedback({ commit, state }, { messageId, feedback }) {
    const message = state.messages.find(({ id }) => id === messageId)
    const nextFeedback = message?.feedback === feedback ? '' : feedback
    const { data } = await AssistantService(this.$client).sendFeedback(
      state.currentChat.uuid,
      messageId,
      nextFeedback
    )
    commit('SET_MESSAGE_FEEDBACK', {
      messageId,
      feedback: data.feedback,
    })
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
  toolCalls: (state) => state.toolCalls,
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

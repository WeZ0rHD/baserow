<template>
  <div class="assistant">
    <div class="assistant__header">
      <a
        v-if="currentChat"
        :title="$t('assistantPanel.newChat')"
        class="assistant__header-icon"
        @click.prevent="startNewChat"
      >
        <i class="iconoir-nav-arrow-left"></i>
      </a>
      <div class="assistant__title">
        <i class="iconoir-sparks"></i>
        <span v-if="!currentChatTitle">{{ $t('assistantPanel.title') }}</span>
        <span v-else>{{ currentChatTitle }}</span>
      </div>
      <div class="assistant__header-actions">
        <a
          :title="$t('assistantPanel.close')"
          class="assistant__header-icon"
          @click.prevent="close"
        >
          <i class="iconoir-cancel"></i>
        </a>
      </div>
    </div>
    <div ref="scrollContainer" class="assistant__content">
      <Alert v-if="errorMessage" type="error-primary">
        {{ errorMessage }}
      </Alert>
      <template v-if="currentChat">
        <div v-if="isLoadingMessages" class="assistant__loading">
          <i class="iconoir-refresh-circle"></i>
        </div>
        <div
          v-for="chatMessage in messages"
          :key="chatMessage.id"
          :class="[
            'assistant__message',
            `assistant__message--${chatMessage.role}`,
          ]"
        >
          <div class="assistant__message-content">
            {{ chatMessage.content }}
          </div>
        </div>
        <div
          v-if="isSending"
          class="assistant__message assistant__message--ai assistant__message--pending"
        >
          <div class="assistant__message-content">
            <i class="iconoir-sparks"></i>
            {{ $t('assistantPanel.thinking') }}
          </div>
        </div>
      </template>
      <template v-else>
        <div class="assistant__welcome">
          <h2>{{ $t('assistantPanel.welcomeTitle') }}</h2>
          <p>{{ $t('assistantPanel.welcomeMessage') }}</p>
        </div>
        <div v-if="chats.length" class="assistant__history">
          <h3>{{ $t('assistantPanel.history') }}</h3>
          <div
            v-for="chat in chats"
            :key="chat.uuid"
            class="assistant__history-item"
          >
            <button
              type="button"
              class="assistant__history-link"
              @click="selectChat(chat)"
            >
              {{ chat.title || $t('assistantPanel.untitled') }}
            </button>
            <button
              type="button"
              class="assistant__history-delete"
              :title="$t('assistantPanel.deleteChat')"
              @click="deleteChat(chat)"
            >
              <i class="iconoir-bin"></i>
            </button>
          </div>
        </div>
      </template>
    </div>
    <div class="assistant__footer">
      <form @submit.prevent="send">
        <textarea
          v-model="message"
          class="assistant__input"
          rows="3"
          :placeholder="$t('assistantPanel.placeholder')"
          :disabled="isSending"
          @keydown.enter.exact.prevent="send"
        ></textarea>
        <div class="assistant__footer-actions">
          <Button
            type="primary"
            size="small"
            :loading="isSending"
            :disabled="!message.trim()"
            @click.prevent="send"
          >
            {{ $t('assistantPanel.send') }}
          </Button>
        </div>
      </form>
    </div>
  </div>
</template>

<script>
import { mapGetters, mapActions } from 'vuex'

const ERROR_MESSAGES = {
  ERROR_ASSISTANT_UNAVAILABLE: 'assistantPanel.errorUnavailable',
  ERROR_ASSISTANT_NO_MODEL: 'assistantPanel.errorNoModel',
  ERROR_ASSISTANT_PROVIDER_ERROR: 'assistantPanel.errorProvider',
}

export default {
  name: 'AssistantPanel',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      message: '',
      errorMessage: '',
    }
  },
  computed: {
    ...mapGetters({
      chats: 'assistant/chats',
      currentChat: 'assistant/currentChat',
      messages: 'assistant/messages',
      isSending: 'assistant/isSending',
      isLoadingMessages: 'assistant/isLoadingMessages',
    }),
    currentChatTitle() {
      return this.currentChat?.title
    },
  },
  watch: {
    workspace: {
      async handler() {
        await this.initialize()
      },
    },
    messages: {
      handler() {
        this.$nextTick(this.scrollToBottom)
      },
      deep: true,
    },
  },
  async mounted() {
    await this.initialize()
  },
  methods: {
    ...mapActions({
      actionFetchChats: 'assistant/fetchChats',
      actionSelectChat: 'assistant/selectChat',
      actionStartNewChat: 'assistant/startNewChat',
      actionSendMessage: 'assistant/sendMessage',
      actionDeleteChat: 'assistant/deleteChat',
      actionReset: 'assistant/reset',
    }),
    async initialize() {
      this.errorMessage = ''
      this.actionReset()
      try {
        await this.actionFetchChats({ workspace: this.workspace })
      } catch (error) {
        this.handleAssistantError(error)
      }
    },
    handleAssistantError(error) {
      const code = error?.handler?.code
      if (code && ERROR_MESSAGES[code]) {
        this.errorMessage = this.$t(ERROR_MESSAGES[code])
      } else {
        this.errorMessage = this.$t('assistantPanel.errorGeneric')
      }
    },
    scrollToBottom() {
      const container = this.$refs.scrollContainer
      if (container) {
        container.scrollTop = container.scrollHeight
      }
    },
    close() {
      this.$bus.$emit('toggle-right-sidebar')
    },
    async startNewChat() {
      this.errorMessage = ''
      this.actionStartNewChat()
    },
    async selectChat(chat) {
      this.errorMessage = ''
      try {
        await this.actionSelectChat({ chat })
      } catch (error) {
        this.handleAssistantError(error)
      }
    },
    async deleteChat(chat) {
      this.errorMessage = ''
      try {
        await this.actionDeleteChat({ chatUuid: chat.uuid })
      } catch (error) {
        this.handleAssistantError(error)
      }
    },
    async send() {
      const content = this.message.trim()
      if (!content || this.isSending) {
        return
      }
      this.errorMessage = ''
      this.message = ''
      try {
        await this.actionSendMessage({
          workspace: this.workspace,
          message: content,
        })
      } catch (error) {
        this.handleAssistantError(error)
        this.message = content
      }
    },
  },
}
</script>

<style scoped>
.assistant {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  font-size: 14px;
}
.assistant__header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  border-bottom: 1px solid #e4e4e7;
}
.assistant__title {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.assistant__header-actions {
  display: flex;
  align-items: center;
}
.assistant__header-icon {
  display: inline-flex;
  padding: 4px;
  color: inherit;
}
.assistant__content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px;
}
.assistant__loading {
  display: flex;
  justify-content: center;
  padding: 16px;
  font-size: 20px;
}
.assistant__message {
  display: flex;
  margin-bottom: 12px;
}
.assistant__message--human {
  justify-content: flex-end;
}
.assistant__message-content {
  max-width: 88%;
  padding: 8px 12px;
  border-radius: 8px;
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.45;
}
.assistant__message--human .assistant__message-content {
  background: #1d4ed8;
  color: #fff;
}
.assistant__message--ai .assistant__message-content {
  background: #f4f4f5;
  color: #18181b;
}
.assistant__message--pending .assistant__message-content {
  opacity: 0.75;
}
.assistant__welcome h2 {
  margin-bottom: 8px;
  font-size: 16px;
  font-weight: 600;
}
.assistant__welcome p {
  color: #52525b;
  line-height: 1.5;
}
.assistant__history {
  margin-top: 20px;
}
.assistant__history h3 {
  margin-bottom: 8px;
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  color: #71717a;
}
.assistant__history-item {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 4px;
}
.assistant__history-link {
  flex: 1;
  padding: 6px 8px;
  text-align: left;
  border: 1px solid #e4e4e7;
  border-radius: 6px;
  background: transparent;
  cursor: pointer;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.assistant__history-delete {
  display: inline-flex;
  padding: 6px;
  border: none;
  background: transparent;
  cursor: pointer;
  color: #71717a;
}
.assistant__footer {
  padding: 12px 16px;
  border-top: 1px solid #e4e4e7;
}
.assistant__input {
  width: 100%;
  padding: 8px;
  border: 1px solid #d4d4d8;
  border-radius: 6px;
  resize: vertical;
  font-family: inherit;
  font-size: 14px;
}
.assistant__footer-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 8px;
}
</style>

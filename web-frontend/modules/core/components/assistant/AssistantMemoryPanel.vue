<template>
  <div class="assistant__memory">
    <div class="assistant__memory-header">
      <button
        type="button"
        class="assistant__memory-back"
        :title="$t('assistantPanel.views.backToChat')"
        :aria-label="$t('assistantPanel.views.backToChat')"
        @click="$emit('back')"
      >
        <i class="iconoir-nav-arrow-left"></i>
      </button>
      <h3 class="assistant__memory-title">
        {{ $t('assistantPanel.memory.title') }}
      </h3>
    </div>
    <div class="assistant__memory-body">
      <Alert v-if="errorMessage" type="error">
        <span>{{ errorMessage }}</span>
        <span v-if="errorDetail" class="assistant__memory-error-detail">
          ({{ errorDetail }})
        </span>
      </Alert>
      <section class="assistant__memory-section">
        <h4 class="assistant__memory-section-title">
          {{ $t('assistantPanel.memory.factsTitle') }}
        </h4>
        <form class="assistant__memory-add" @submit.prevent="submitMemory">
          <label class="assistant__memory-label" for="kuma-memory-content">
            {{ $t('assistantPanel.memory.addLabel') }}
          </label>
          <textarea
            id="kuma-memory-content"
            v-model="newMemory"
            class="assistant__memory-textarea"
            rows="2"
            :disabled="isAddingMemory"
            :placeholder="$t('assistantPanel.memory.addPlaceholder')"
          ></textarea>
          <div class="assistant__memory-add-actions">
            <Button
              type="primary"
              size="small"
              :loading="isAddingMemory"
              :disabled="isAddingMemory || !newMemory.trim()"
            >
              {{ $t('assistantPanel.memory.add') }}
            </Button>
          </div>
        </form>
        <div v-if="isLoadingMemories" class="assistant__memory-loading">
          <i class="iconoir-refresh-circle"></i>
          <span>{{ $t('assistantPanel.memory.loadingFacts') }}</span>
        </div>
        <p v-else-if="!memories.length" class="assistant__memory-empty">
          {{ $t('assistantPanel.memory.factsEmpty') }}
        </p>
        <ul v-else class="assistant__memory-list">
          <li
            v-for="memory in memories"
            :key="memory.id"
            class="assistant__memory-item"
          >
            <div class="assistant__memory-item-content">
              {{ memory.content }}
            </div>
            <div class="assistant__memory-item-meta">
              <span
                :class="[
                  'assistant__memory-source',
                  `assistant__memory-source--${memory.source}`,
                ]"
              >
                {{ sourceLabel(memory.source) }}
              </span>
              <span class="assistant__memory-date">
                {{ formatDate(memory.created_on) }}
              </span>
              <button
                type="button"
                class="assistant__memory-delete"
                :title="$t('assistantPanel.memory.deleteFact')"
                :aria-label="$t('assistantPanel.memory.deleteFact')"
                :disabled="busyMemoryId !== null || isAddingMemory"
                @click="removeMemory(memory)"
              >
                <i
                  :class="
                    busyMemoryId === memory.id
                      ? 'iconoir-refresh-circle'
                      : 'iconoir-bin'
                  "
                ></i>
              </button>
            </div>
          </li>
        </ul>
      </section>
      <section class="assistant__memory-section">
        <h4 class="assistant__memory-section-title">
          {{ $t('assistantPanel.memory.documentsTitle') }}
        </h4>
        <p class="assistant__memory-hint">
          {{ $t('assistantPanel.memory.documentsHint') }}
        </p>
        <div class="assistant__memory-upload">
          <label class="assistant__memory-label" for="kuma-document-file">
            {{ $t('assistantPanel.memory.fileLabel') }}
          </label>
          <input
            id="kuma-document-file"
            ref="fileInput"
            class="assistant__memory-file-input"
            type="file"
            accept=".txt,.md,.markdown,.csv,.json,.log"
            :disabled="isUploadingDocument"
            @change="onFileChange"
          />
          <div class="assistant__memory-upload-actions">
            <Button
              type="secondary"
              size="small"
              icon="iconoir-upload"
              :loading="isUploadingDocument"
              :disabled="isUploadingDocument || !selectedFile"
              @click.prevent="uploadDocument"
            >
              {{ $t('assistantPanel.memory.upload') }}
            </Button>
            <span v-if="selectedFile" class="assistant__memory-file-name">
              {{ selectedFile.name }}
            </span>
          </div>
        </div>
        <div v-if="isLoadingDocuments" class="assistant__memory-loading">
          <i class="iconoir-refresh-circle"></i>
          <span>{{ $t('assistantPanel.memory.loadingDocuments') }}</span>
        </div>
        <p v-else-if="!documents.length" class="assistant__memory-empty">
          {{ $t('assistantPanel.memory.documentsEmpty') }}
        </p>
        <ul v-else class="assistant__memory-list">
          <li
            v-for="document in documents"
            :key="document.id"
            class="assistant__memory-item assistant__memory-item--document"
          >
            <div class="assistant__memory-document-info">
              <div class="assistant__memory-document-name">
                {{ document.name }}
              </div>
              <div class="assistant__memory-item-meta">
                <span class="assistant__memory-date">
                  {{
                    $t('assistantPanel.memory.chunks', {
                      count: formatNumber(document.chunks_count),
                    })
                  }}
                </span>
                <span class="assistant__memory-date">
                  {{ formatDate(document.created_on) }}
                </span>
              </div>
            </div>
            <button
              type="button"
              class="assistant__memory-delete"
              :title="$t('assistantPanel.memory.deleteDocument')"
              :aria-label="$t('assistantPanel.memory.deleteDocument')"
              :disabled="
                busyDocumentId !== null || isUploadingDocument
              "
              @click="removeDocument(document)"
            >
              <i
                :class="
                  busyDocumentId === document.id
                    ? 'iconoir-refresh-circle'
                    : 'iconoir-bin'
                "
              ></i>
            </button>
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>

<script>
import { mapGetters, mapActions } from 'vuex'

import {
  resolveAssistantErrorDetail,
} from '@baserow/modules/core/services/assistant'
import {
  formatDateTime,
  formatNumber as formatNumberValue,
} from '@baserow/modules/core/utils/assistantFormat'

export default {
  name: 'AssistantMemoryPanel',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
  },
  emits: ['back'],
  data() {
    return {
      errorMessage: '',
      errorDetail: '',
      newMemory: '',
      selectedFile: null,
      busyMemoryId: null,
      busyDocumentId: null,
    }
  },
  computed: {
    ...mapGetters({
      memories: 'assistantMemory/memories',
      documents: 'assistantMemory/documents',
      isLoadingMemories: 'assistantMemory/isLoadingMemories',
      isLoadingDocuments: 'assistantMemory/isLoadingDocuments',
      isAddingMemory: 'assistantMemory/isAddingMemory',
      isUploadingDocument: 'assistantMemory/isUploadingDocument',
    }),
  },
  watch: {
    workspace: {
      handler() {
        this.initialize()
      },
    },
  },
  async mounted() {
    await this.initialize()
  },
  methods: {
    ...mapActions({
      actionFetchMemories: 'assistantMemory/fetchMemories',
      actionAddMemory: 'assistantMemory/addMemory',
      actionDeleteMemory: 'assistantMemory/deleteMemory',
      actionFetchDocuments: 'assistantMemory/fetchDocuments',
      actionUploadDocument: 'assistantMemory/uploadDocument',
      actionDeleteDocument: 'assistantMemory/deleteDocument',
      actionReset: 'assistantMemory/reset',
    }),
    async initialize() {
      this.clearError()
      this.newMemory = ''
      this.selectedFile = null
      this.busyMemoryId = null
      this.busyDocumentId = null
      this.resetFileInput()
      this.actionReset()
      await Promise.all([this.loadMemories(), this.loadDocuments()])
    },
    clearError() {
      this.errorMessage = ''
      this.errorDetail = ''
    },
    async setError(error, genericKey) {
      const detail = await resolveAssistantErrorDetail(error)
      this.errorMessage = this.$t(genericKey)
      this.errorDetail = detail
    },
    resetFileInput() {
      if (this.$refs.fileInput) {
        this.$refs.fileInput.value = ''
      }
    },
    formatDate(value) {
      return formatDateTime(value)
    },
    formatNumber(value) {
      return formatNumberValue(value)
    },
    sourceLabel(source) {
      if (source === 'manual') {
        return this.$t('assistantPanel.memory.sourceManual')
      }
      if (source === 'chat') {
        return this.$t('assistantPanel.memory.sourceChat')
      }
      return source || ''
    },
    async loadMemories() {
      try {
        await this.actionFetchMemories({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.memory.errorLoad')
      }
    },
    async loadDocuments() {
      try {
        await this.actionFetchDocuments({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.memory.errorLoad')
      }
    },
    async submitMemory() {
      const content = this.newMemory.trim()
      if (!content || this.isAddingMemory) {
        return
      }
      this.clearError()
      try {
        await this.actionAddMemory({
          workspace: this.workspace,
          content,
        })
        this.newMemory = ''
        await this.actionFetchMemories({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.memory.errorAdd')
      }
    },
    async removeMemory(memory) {
      if (this.busyMemoryId !== null) {
        return
      }
      this.clearError()
      this.busyMemoryId = memory.id
      try {
        await this.actionDeleteMemory({ memoryId: memory.id })
        await this.actionFetchMemories({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.memory.errorDelete')
      } finally {
        this.busyMemoryId = null
      }
    },
    onFileChange(event) {
      const files = event.target.files
      this.selectedFile = files && files.length ? files[0] : null
    },
    async uploadDocument() {
      if (!this.selectedFile || this.isUploadingDocument) {
        return
      }
      this.clearError()
      try {
        await this.actionUploadDocument({
          workspace: this.workspace,
          file: this.selectedFile,
        })
        this.selectedFile = null
        this.resetFileInput()
        await this.actionFetchDocuments({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.memory.errorUpload')
      }
    },
    async removeDocument(document) {
      if (this.busyDocumentId !== null) {
        return
      }
      this.clearError()
      this.busyDocumentId = document.id
      try {
        await this.actionDeleteDocument({ documentId: document.id })
        await this.actionFetchDocuments({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.memory.errorDelete')
      } finally {
        this.busyDocumentId = null
      }
    },
  },
}
</script>

<style scoped>
.assistant__memory {
  display: flex;
  flex: 1;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  font-size: 14px;
}
.assistant__memory-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid #e4e4e7;
}
.assistant__memory-back {
  display: inline-flex;
  align-items: center;
  padding: 4px;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.assistant__memory-title {
  flex: 1;
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}
.assistant__memory-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px;
}
.assistant__memory-error-detail {
  opacity: 0.8;
  font-size: 12px;
  word-break: break-word;
}
.assistant__memory-section {
  margin-bottom: 18px;
}
.assistant__memory-section-title {
  margin: 0 0 8px;
  color: #71717a;
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
}
.assistant__memory-hint {
  margin: 0 0 8px;
  color: #71717a;
  font-size: 12px;
}
.assistant__memory-add,
.assistant__memory-upload {
  margin-bottom: 10px;
  padding: 10px;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
  background: #fafafa;
}
.assistant__memory-label {
  display: block;
  margin-bottom: 4px;
  color: #52525b;
  font-size: 12px;
}
.assistant__memory-textarea {
  width: 100%;
  padding: 6px 8px;
  border: 1px solid #d4d4d8;
  border-radius: 6px;
  background: #fff;
  font-family: inherit;
  font-size: 13px;
  resize: vertical;
  box-sizing: border-box;
}
.assistant__memory-add-actions,
.assistant__memory-upload-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}
.assistant__memory-upload-actions {
  justify-content: flex-start;
}
.assistant__memory-file-input {
  width: 100%;
  font-size: 12px;
}
.assistant__memory-file-name {
  overflow: hidden;
  color: #3f3f46;
  font-size: 12px;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.assistant__memory-loading,
.assistant__memory-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 12px;
  color: #71717a;
  font-size: 13px;
}
.assistant__memory-list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.assistant__memory-item {
  margin-bottom: 8px;
  padding: 8px 10px;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
  background: #fff;
}
.assistant__memory-item--document {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.assistant__memory-item-content {
  font-size: 13px;
  line-height: 1.4;
  white-space: pre-wrap;
  word-break: break-word;
}
.assistant__memory-item-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  color: #71717a;
  font-size: 11px;
}
.assistant__memory-source {
  padding: 1px 6px;
  border-radius: 999px;
  background: #e4e4e7;
  color: #3f3f46;
}
.assistant__memory-source--manual {
  background: #e0e7ff;
  color: #3730a3;
}
.assistant__memory-source--chat {
  background: #dcfce7;
  color: #166534;
}
.assistant__memory-date {
  color: #71717a;
}
.assistant__memory-delete {
  display: inline-flex;
  margin-left: auto;
  padding: 4px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: #71717a;
  cursor: pointer;
}
.assistant__memory-delete:hover:not(:disabled) {
  background: #e4e4e7;
  color: #18181b;
}
.assistant__memory-delete:disabled {
  opacity: 0.5;
  cursor: default;
}
.assistant__memory-document-info {
  min-width: 0;
  flex: 1;
}
.assistant__memory-document-name {
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.assistant__memory-item--document .assistant__memory-delete {
  margin-left: 0;
  flex-shrink: 0;
}
</style>

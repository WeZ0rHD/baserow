<template>
  <div class="assistant__usage">
    <div class="assistant__usage-header">
      <button
        type="button"
        class="assistant__usage-back"
        :title="$t('assistantPanel.views.backToChat')"
        :aria-label="$t('assistantPanel.views.backToChat')"
        @click="$emit('back')"
      >
        <i class="iconoir-nav-arrow-left"></i>
      </button>
      <h3 class="assistant__usage-title">
        {{ $t('assistantPanel.usage.title') }}
      </h3>
    </div>
    <div class="assistant__usage-body">
      <Alert v-if="errorMessage" type="error">
        <span>{{ errorMessage }}</span>
        <span v-if="errorDetail" class="assistant__usage-error-detail">
          ({{ errorDetail }})
        </span>
      </Alert>
      <div v-if="isLoading" class="assistant__usage-loading">
        <i class="iconoir-refresh-circle"></i>
        <span>{{ $t('assistantPanel.usage.loading') }}</span>
      </div>
      <template v-else>
        <section class="assistant__usage-section">
          <h4 class="assistant__usage-section-title">
            {{ $t('assistantPanel.usage.totalsTitle') }}
          </h4>
          <div class="assistant__usage-cards">
            <div class="assistant__usage-card">
              <span class="assistant__usage-card-label">
                {{ $t('assistantPanel.usage.requests') }}
              </span>
              <span class="assistant__usage-card-value">
                {{ formatNumber(totals.requests) }}
              </span>
            </div>
            <div class="assistant__usage-card">
              <span class="assistant__usage-card-label">
                {{ $t('assistantPanel.usage.promptTokens') }}
              </span>
              <span class="assistant__usage-card-value">
                {{ formatNumber(totals.prompt_tokens) }}
              </span>
            </div>
            <div class="assistant__usage-card">
              <span class="assistant__usage-card-label">
                {{ $t('assistantPanel.usage.completionTokens') }}
              </span>
              <span class="assistant__usage-card-value">
                {{ formatNumber(totals.completion_tokens) }}
              </span>
            </div>
            <div class="assistant__usage-card">
              <span class="assistant__usage-card-label">
                {{ $t('assistantPanel.usage.totalTokens') }}
              </span>
              <span class="assistant__usage-card-value">
                {{ formatNumber(totals.total_tokens) }}
              </span>
            </div>
          </div>
        </section>
        <section class="assistant__usage-section">
          <h4 class="assistant__usage-section-title">
            {{ $t('assistantPanel.usage.exportTitle') }}
          </h4>
          <div v-if="currentChatUuid" class="assistant__usage-export-row">
            <Button
              type="secondary"
              size="small"
              icon="iconoir-download"
              :loading="exportingKey === 'chat-md'"
              :disabled="isExporting"
              @click.prevent="exportChat('md')"
            >
              {{ $t('assistantPanel.usage.exportChatMarkdown') }}
            </Button>
            <Button
              type="secondary"
              size="small"
              icon="iconoir-download"
              :loading="exportingKey === 'chat-json'"
              :disabled="isExporting"
              @click.prevent="exportChat('json')"
            >
              {{ $t('assistantPanel.usage.exportChatJson') }}
            </Button>
          </div>
          <p
            v-else
            class="assistant__usage-export-hint"
          >
            {{ $t('assistantPanel.usage.exportChatUnavailable') }}
          </p>
          <div class="assistant__usage-export-row">
            <Button
              type="secondary"
              size="small"
              icon="iconoir-download"
              :loading="exportingKey === 'workspace'"
              :disabled="isExporting"
              @click.prevent="exportWorkspace"
            >
              {{ $t('assistantPanel.usage.exportWorkspace') }}
            </Button>
          </div>
          <p v-if="lastExportFilename" class="assistant__usage-export-done">
            {{ $t('assistantPanel.usage.exportDone', { filename: lastExportFilename }) }}
          </p>
        </section>
        <section class="assistant__usage-section">
          <h4 class="assistant__usage-section-title">
            {{ $t('assistantPanel.usage.byModelTitle') }}
          </h4>
          <div
            v-if="!byModel.length"
            class="assistant__usage-empty"
          >
            {{ $t('assistantPanel.usage.byModelEmpty') }}
          </div>
          <div v-else class="assistant__usage-table-wrapper">
            <table class="assistant__usage-table">
              <thead>
                <tr>
                  <th>{{ $t('assistantPanel.usage.model') }}</th>
                  <th class="assistant__usage-number">
                    {{ $t('assistantPanel.usage.colRequests') }}
                  </th>
                  <th class="assistant__usage-number">
                    {{ $t('assistantPanel.usage.colPrompt') }}
                  </th>
                  <th class="assistant__usage-number">
                    {{ $t('assistantPanel.usage.colCompletion') }}
                  </th>
                  <th class="assistant__usage-number">
                    {{ $t('assistantPanel.usage.colTotal') }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in byModel" :key="row.model || 'unknown'">
                  <td>{{ row.model || $t('assistantPanel.usage.unknownModel') }}</td>
                  <td class="assistant__usage-number">
                    {{ formatNumber(row.requests) }}
                  </td>
                  <td class="assistant__usage-number">
                    {{ formatNumber(row.prompt_tokens) }}
                  </td>
                  <td class="assistant__usage-number">
                    {{ formatNumber(row.completion_tokens) }}
                  </td>
                  <td class="assistant__usage-number">
                    {{ formatNumber(row.total_tokens) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <section class="assistant__usage-section">
          <h4 class="assistant__usage-section-title">
            {{ $t('assistantPanel.usage.recentTitle') }}
          </h4>
          <p v-if="!recent.length" class="assistant__usage-empty">
            {{ $t('assistantPanel.usage.recentEmpty') }}
          </p>
          <ul v-else class="assistant__usage-recent-list">
            <li
              v-for="entry in recent"
              :key="entry.id"
              class="assistant__usage-recent-item"
            >
              <div class="assistant__usage-recent-header">
                <span class="assistant__usage-recent-model">
                  {{ entry.model || $t('assistantPanel.usage.unknownModel') }}
                </span>
                <span class="assistant__usage-recent-date">
                  {{ formatDate(entry.created_on) }}
                </span>
              </div>
              <div class="assistant__usage-recent-meta">
                <span v-if="entry.operation" class="assistant__usage-recent-op">
                  {{ entry.operation }}
                </span>
                <span>
                  {{
                    $t('assistantPanel.usage.tokensSummary', {
                      prompt: formatNumber(entry.prompt_tokens),
                      completion: formatNumber(entry.completion_tokens),
                      total: formatNumber(entry.total_tokens),
                    })
                  }}
                </span>
              </div>
            </li>
          </ul>
        </section>
      </template>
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
  name: 'AssistantUsagePanel',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
    currentChatUuid: {
      type: String,
      required: false,
      default: null,
    },
  },
  emits: ['back'],
  data() {
    return {
      errorMessage: '',
      errorDetail: '',
      exportingKey: '',
      lastExportFilename: '',
    }
  },
  computed: {
    ...mapGetters({
      totals: 'assistantUsage/totals',
      byModel: 'assistantUsage/byModel',
      recent: 'assistantUsage/recent',
      isLoading: 'assistantUsage/isLoading',
      isExporting: 'assistantUsage/isExporting',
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
      actionFetchUsage: 'assistantUsage/fetchUsage',
      actionExportChat: 'assistantUsage/exportChat',
      actionExportWorkspace: 'assistantUsage/exportWorkspace',
      actionReset: 'assistantUsage/reset',
    }),
    async initialize() {
      this.clearError()
      this.exportingKey = ''
      this.lastExportFilename = ''
      this.actionReset()
      try {
        await this.actionFetchUsage({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.usage.errorLoad')
      }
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
    formatDate(value) {
      return formatDateTime(value)
    },
    formatNumber(value) {
      return formatNumberValue(value)
    },
    async runExport(callback, key) {
      this.clearError()
      this.lastExportFilename = ''
      this.exportingKey = key
      try {
        const filename = await callback()
        this.lastExportFilename = filename || ''
      } catch (error) {
        await this.setError(error, 'assistantPanel.usage.errorExport')
      } finally {
        this.exportingKey = ''
      }
    },
    async exportChat(format) {
      if (this.isExporting || !this.currentChatUuid) {
        return
      }
      const key = format === 'md' ? 'chat-md' : 'chat-json'
      await this.runExport(
        async () =>
          this.actionExportChat({
            chatUuid: this.currentChatUuid,
            format,
          }),
        key
      )
    },
    async exportWorkspace() {
      if (this.isExporting) {
        return
      }
      await this.runExport(
        async () =>
          this.actionExportWorkspace({ workspace: this.workspace }),
        'workspace'
      )
    },
  },
}
</script>

<style scoped>
.assistant__usage {
  display: flex;
  flex: 1;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  font-size: 14px;
}
.assistant__usage-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid #e4e4e7;
}
.assistant__usage-back {
  display: inline-flex;
  align-items: center;
  padding: 4px;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.assistant__usage-title {
  flex: 1;
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}
.assistant__usage-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px;
}
.assistant__usage-error-detail {
  opacity: 0.8;
  font-size: 12px;
  word-break: break-word;
}
.assistant__usage-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 16px;
  color: #71717a;
  font-size: 13px;
}
.assistant__usage-section {
  margin-bottom: 18px;
}
.assistant__usage-section-title {
  margin: 0 0 8px;
  color: #71717a;
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
}
.assistant__usage-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.assistant__usage-card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
  background: #fafafa;
}
.assistant__usage-card-label {
  color: #71717a;
  font-size: 11px;
}
.assistant__usage-card-value {
  font-size: 18px;
  font-weight: 600;
}
.assistant__usage-export-row {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  margin-bottom: 6px;
}
.assistant__usage-export-hint {
  margin: 0 0 8px;
  color: #71717a;
  font-size: 12px;
}
.assistant__usage-export-done {
  margin: 6px 0 0;
  color: #166534;
  font-size: 12px;
  word-break: break-word;
}
.assistant__usage-empty {
  margin: 0;
  padding: 8px;
  color: #71717a;
  font-size: 13px;
}
.assistant__usage-table-wrapper {
  overflow-x: auto;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
}
.assistant__usage-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.assistant__usage-table th,
.assistant__usage-table td {
  padding: 6px 8px;
  border-bottom: 1px solid #f4f4f5;
  text-align: left;
  white-space: nowrap;
}
.assistant__usage-table th {
  color: #71717a;
  font-size: 11px;
  font-weight: 600;
}
.assistant__usage-table tbody tr:last-child td {
  border-bottom: none;
}
.assistant__usage-number {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.assistant__usage-recent-list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.assistant__usage-recent-item {
  margin-bottom: 6px;
  padding: 8px 10px;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
  background: #fff;
}
.assistant__usage-recent-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.assistant__usage-recent-model {
  overflow: hidden;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.assistant__usage-recent-date {
  flex-shrink: 0;
  color: #71717a;
  font-size: 11px;
}
.assistant__usage-recent-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
  color: #52525b;
  font-size: 11px;
}
.assistant__usage-recent-op {
  padding: 0 6px;
  border-radius: 999px;
  background: #e4e4e7;
  color: #3f3f46;
}
</style>

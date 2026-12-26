<template>
  <div class="assistant__schedules">
    <div class="assistant__schedules-header">
      <button
        type="button"
        class="assistant__schedules-back"
        :title="$t('assistantPanel.views.backToChat')"
        :aria-label="$t('assistantPanel.views.backToChat')"
        @click="$emit('back')"
      >
        <i class="iconoir-nav-arrow-left"></i>
      </button>
      <h3 class="assistant__schedules-title">
        {{ $t('assistantPanel.schedules.title') }}
      </h3>
      <Button
        type="primary"
        size="small"
        :disabled="isLoading || isSaving"
        @click.prevent="openCreateForm"
      >
        {{ $t('assistantPanel.schedules.new') }}
      </Button>
    </div>
    <div class="assistant__schedules-body">
      <Alert v-if="errorMessage" type="error">
        <span>{{ errorMessage }}</span>
        <span v-if="errorDetail" class="assistant__schedules-error-detail">
          ({{ errorDetail }})
        </span>
      </Alert>
      <form
        v-if="formOpen"
        class="assistant__schedules-form"
        @submit.prevent="submitForm"
      >
        <h4 class="assistant__schedules-form-title">
          {{
            formMode === 'edit'
              ? $t('assistantPanel.schedules.editTitle')
              : $t('assistantPanel.schedules.createTitle')
          }}
        </h4>
        <label class="assistant__schedules-label" for="kuma-schedule-name">
          {{ $t('assistantPanel.schedules.name') }}
        </label>
        <input
          id="kuma-schedule-name"
          v-model="form.name"
          class="assistant__schedules-input"
          type="text"
          maxlength="255"
          :disabled="isSaving"
          :placeholder="$t('assistantPanel.schedules.namePlaceholder')"
        />
        <label class="assistant__schedules-label" for="kuma-schedule-prompt">
          {{ $t('assistantPanel.schedules.prompt') }}
        </label>
        <textarea
          id="kuma-schedule-prompt"
          v-model="form.prompt"
          class="assistant__schedules-textarea"
          rows="4"
          :disabled="isSaving"
          :placeholder="$t('assistantPanel.schedules.promptPlaceholder')"
        ></textarea>
        <label class="assistant__schedules-label" for="kuma-schedule-model">
          {{ $t('assistantPanel.schedules.model') }}
        </label>
        <select
          id="kuma-schedule-model"
          v-model="form.model"
          class="assistant__schedules-select"
          :disabled="isSaving"
        >
          <option value="">
            {{ $t('assistantPanel.schedules.defaultModel') }}
          </option>
          <option v-for="model in modelOptions" :key="model" :value="model">
            {{ model }}
          </option>
        </select>
        <label class="assistant__schedules-label" for="kuma-schedule-interval">
          {{ $t('assistantPanel.schedules.interval') }}
        </label>
        <input
          id="kuma-schedule-interval"
          v-model.number="form.interval_minutes"
          class="assistant__schedules-input"
          type="number"
          min="15"
          max="10080"
          step="1"
          :disabled="isSaving"
        />
        <p class="assistant__schedules-hint">
          {{ $t('assistantPanel.schedules.intervalHint') }}
        </p>
        <label class="assistant__schedules-checkbox" for="kuma-schedule-enabled">
          <input
            id="kuma-schedule-enabled"
            v-model="form.enabled"
            type="checkbox"
            :disabled="isSaving"
          />
          <span>{{ $t('assistantPanel.schedules.enabled') }}</span>
        </label>
        <div class="assistant__schedules-form-actions">
          <Button
            type="secondary"
            size="small"
            :disabled="isSaving"
            @click.prevent="closeForm"
          >
            {{ $t('assistantPanel.schedules.cancel') }}
          </Button>
          <Button
            type="primary"
            size="small"
            :loading="isSaving"
            :disabled="isSaving || !isFormValid"
          >
            {{ $t('assistantPanel.schedules.save') }}
          </Button>
        </div>
      </form>
      <div v-if="isLoading" class="assistant__schedules-loading">
        <i class="iconoir-refresh-circle"></i>
        <span>{{ $t('assistantPanel.schedules.loading') }}</span>
      </div>
      <p
        v-else-if="!schedules.length"
        class="assistant__schedules-empty"
      >
        {{ $t('assistantPanel.schedules.empty') }}
      </p>
      <ul v-else class="assistant__schedules-list">
        <li
          v-for="schedule in schedules"
          :key="schedule.id"
          class="assistant__schedules-item"
        >
          <div class="assistant__schedules-item-header">
            <span class="assistant__schedules-item-name">
              {{ schedule.name }}
            </span>
            <span
              :class="[
                'assistant__schedules-status',
                schedule.enabled
                  ? 'assistant__schedules-status--enabled'
                  : 'assistant__schedules-status--disabled',
              ]"
            >
              {{
                schedule.enabled
                  ? $t('assistantPanel.schedules.enabledBadge')
                  : $t('assistantPanel.schedules.disabledBadge')
              }}
            </span>
          </div>
          <p class="assistant__schedules-prompt">
            {{ truncate(schedule.prompt, 140) }}
          </p>
          <div class="assistant__schedules-meta">
            <div class="assistant__schedules-meta-row">
              <span class="assistant__schedules-meta-label">
                {{ $t('assistantPanel.schedules.interval') }}
              </span>
              <span class="assistant__schedules-meta-value">
                {{ formatInterval(schedule.interval_minutes) }}
              </span>
            </div>
            <div class="assistant__schedules-meta-row">
              <span class="assistant__schedules-meta-label">
                {{ $t('assistantPanel.schedules.model') }}
              </span>
              <span class="assistant__schedules-meta-value">
                {{ schedule.model || $t('assistantPanel.schedules.defaultModel') }}
              </span>
            </div>
            <div class="assistant__schedules-meta-row">
              <span class="assistant__schedules-meta-label">
                {{ $t('assistantPanel.schedules.nextRun') }}
              </span>
              <span class="assistant__schedules-meta-value">
                {{ formatDate(schedule.next_run_at) || notAvailable }}
              </span>
            </div>
            <div class="assistant__schedules-meta-row">
              <span class="assistant__schedules-meta-label">
                {{ $t('assistantPanel.schedules.lastRun') }}
              </span>
              <span class="assistant__schedules-meta-value">
                {{ formatDate(schedule.last_run_at) || $t('assistantPanel.schedules.never') }}
              </span>
            </div>
          </div>
          <div
            v-if="schedule.last_status || schedule.last_result"
            class="assistant__schedules-result"
          >
            <div class="assistant__schedules-result-header">
              <span class="assistant__schedules-meta-label">
                {{ $t('assistantPanel.schedules.result') }}
              </span>
              <span
                v-if="schedule.last_status"
                :class="[
                  'assistant__schedules-status',
                  `assistant__schedules-status--${schedule.last_status}`,
                ]"
              >
                {{ statusLabel(schedule.last_status) }}
              </span>
            </div>
            <p
              v-if="schedule.last_result"
              class="assistant__schedules-result-text"
            >
              {{ truncate(schedule.last_result, 280) }}
            </p>
          </div>
          <div class="assistant__schedules-actions">
            <Button
              type="secondary"
              size="small"
              icon="iconoir-play"
              :loading="busyId === schedule.id && busyAction === 'run'"
              :disabled="busyId !== null || isSaving"
              @click.prevent="runNow(schedule)"
            >
              {{ $t('assistantPanel.schedules.runNow') }}
            </Button>
            <Button
              type="secondary"
              size="small"
              icon="iconoir-edit-pencil"
              :disabled="busyId !== null || isSaving"
              @click.prevent="openEditForm(schedule)"
            >
              {{ $t('assistantPanel.schedules.edit') }}
            </Button>
            <Button
              type="secondary"
              size="small"
              :loading="busyId === schedule.id && busyAction === 'toggle'"
              :disabled="busyId !== null || isSaving"
              @click.prevent="toggleEnabled(schedule)"
            >
              {{
                schedule.enabled
                  ? $t('assistantPanel.schedules.disable')
                  : $t('assistantPanel.schedules.enable')
              }}
            </Button>
            <Button
              type="secondary"
              size="small"
              icon="iconoir-bin"
              :loading="busyId === schedule.id && busyAction === 'delete'"
              :disabled="busyId !== null || isSaving"
              @click.prevent="removeSchedule(schedule)"
            >
              {{ $t('assistantPanel.schedules.delete') }}
            </Button>
          </div>
        </li>
      </ul>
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
  truncateText,
} from '@baserow/modules/core/utils/assistantFormat'

const ERROR_MESSAGE_KEYS = {
  ERROR_ASSISTANT_SCHEDULE_INVALID: 'assistantPanel.schedules.errorInvalid',
  ERROR_ASSISTANT_SCHEDULE_DOES_NOT_EXIST:
    'assistantPanel.schedules.errorNotFound',
}

const MIN_INTERVAL_MINUTES = 15
const MAX_INTERVAL_MINUTES = 10080

export default {
  name: 'AssistantSchedulesPanel',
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
      formOpen: false,
      formMode: 'create',
      editingId: null,
      form: this.emptyForm(),
      busyId: null,
      busyAction: '',
    }
  },
  computed: {
    ...mapGetters({
      schedules: 'assistantSchedules/schedules',
      isLoading: 'assistantSchedules/isLoading',
      isSaving: 'assistantSchedules/isSaving',
      models: 'assistant/models',
    }),
    modelOptions() {
      return this.models || []
    },
    notAvailable() {
      return this.$t('assistantPanel.common.notAvailable')
    },
    isFormValid() {
      const interval = Number(this.form.interval_minutes)
      return (
        this.form.name.trim() !== '' &&
        this.form.prompt.trim() !== '' &&
        Number.isInteger(interval) &&
        interval >= MIN_INTERVAL_MINUTES &&
        interval <= MAX_INTERVAL_MINUTES
      )
    },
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
      actionFetchSchedules: 'assistantSchedules/fetchSchedules',
      actionCreateSchedule: 'assistantSchedules/createSchedule',
      actionUpdateSchedule: 'assistantSchedules/updateSchedule',
      actionDeleteSchedule: 'assistantSchedules/deleteSchedule',
      actionRunSchedule: 'assistantSchedules/runSchedule',
      actionReset: 'assistantSchedules/reset',
    }),
    emptyForm() {
      return {
        name: '',
        prompt: '',
        model: '',
        interval_minutes: 1440,
        enabled: true,
      }
    },
    async initialize() {
      this.clearError()
      this.formOpen = false
      this.formMode = 'create'
      this.editingId = null
      this.form = this.emptyForm()
      this.busyId = null
      this.busyAction = ''
      this.actionReset()
      try {
        await this.actionFetchSchedules({ workspace: this.workspace })
      } catch (error) {
        await this.setError(error, 'assistantPanel.schedules.errorLoad')
      }
    },
    clearError() {
      this.errorMessage = ''
      this.errorDetail = ''
    },
    async setError(error, genericKey) {
      const detail = await resolveAssistantErrorDetail(error)
      const mappedKey = detail ? ERROR_MESSAGE_KEYS[detail] : ''
      this.errorMessage = this.$t(mappedKey || genericKey)
      this.errorDetail = detail
    },
    formatDate(value) {
      return formatDateTime(value)
    },
    truncate(value, maxLength) {
      return truncateText(value, maxLength)
    },
    formatInterval(minutes) {
      const value = Number(minutes) || 0
      if (value >= 1440 && value % 1440 === 0) {
        return this.$t('assistantPanel.schedules.everyDays', {
          count: value / 1440,
        })
      }
      if (value >= 60 && value % 60 === 0) {
        return this.$t('assistantPanel.schedules.everyHours', {
          count: value / 60,
        })
      }
      return this.$t('assistantPanel.schedules.everyMinutes', { count: value })
    },
    statusLabel(status) {
      if (status === 'success') {
        return this.$t('assistantPanel.schedules.statusSuccess')
      }
      if (status === 'error') {
        return this.$t('assistantPanel.schedules.statusError')
      }
      return status
    },
    openCreateForm() {
      this.clearError()
      this.formMode = 'create'
      this.editingId = null
      this.form = this.emptyForm()
      this.formOpen = true
    },
    openEditForm(schedule) {
      this.clearError()
      this.formMode = 'edit'
      this.editingId = schedule.id
      this.form = {
        name: schedule.name || '',
        prompt: schedule.prompt || '',
        model: schedule.model || '',
        interval_minutes: schedule.interval_minutes || 1440,
        enabled: Boolean(schedule.enabled),
      }
      this.formOpen = true
    },
    closeForm() {
      this.formOpen = false
      this.formMode = 'create'
      this.editingId = null
      this.form = this.emptyForm()
    },
    async submitForm() {
      if (!this.isFormValid || this.isSaving) {
        return
      }
      this.clearError()
      const payload = {
        name: this.form.name.trim(),
        prompt: this.form.prompt.trim(),
        model: this.form.model || null,
        interval_minutes: Number(this.form.interval_minutes),
        enabled: this.form.enabled,
      }
      try {
        if (this.formMode === 'edit' && this.editingId !== null) {
          await this.actionUpdateSchedule({
            scheduleId: this.editingId,
            payload,
          })
        } else {
          await this.actionCreateSchedule({
            workspace: this.workspace,
            payload,
          })
        }
        this.closeForm()
      } catch (error) {
        await this.setError(error, 'assistantPanel.schedules.errorSave')
      }
    },
    async runBusyAction(schedule, action, callback, genericKey) {
      if (this.busyId !== null) {
        return
      }
      this.clearError()
      this.busyId = schedule.id
      this.busyAction = action
      try {
        await callback()
      } catch (error) {
        await this.setError(error, genericKey)
      } finally {
        this.busyId = null
        this.busyAction = ''
      }
    },
    async runNow(schedule) {
      await this.runBusyAction(
        schedule,
        'run',
        async () => {
          await this.actionRunSchedule({ scheduleId: schedule.id })
        },
        'assistantPanel.schedules.errorRun'
      )
    },
    async toggleEnabled(schedule) {
      await this.runBusyAction(
        schedule,
        'toggle',
        async () => {
          await this.actionUpdateSchedule({
            scheduleId: schedule.id,
            payload: { enabled: !schedule.enabled },
          })
        },
        'assistantPanel.schedules.errorToggle'
      )
    },
    async removeSchedule(schedule) {
      await this.runBusyAction(
        schedule,
        'delete',
        async () => {
          await this.actionDeleteSchedule({ scheduleId: schedule.id })
          if (this.editingId === schedule.id) {
            this.closeForm()
          }
        },
        'assistantPanel.schedules.errorDelete'
      )
    },
  },
}
</script>

<style scoped>
.assistant__schedules {
  display: flex;
  flex: 1;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  font-size: 14px;
}
.assistant__schedules-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid #e4e4e7;
}
.assistant__schedules-back {
  display: inline-flex;
  align-items: center;
  padding: 4px;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.assistant__schedules-title {
  flex: 1;
  margin: 0;
  font-size: 14px;
  font-weight: 600;
}
.assistant__schedules-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px;
}
.assistant__schedules-error-detail {
  opacity: 0.8;
  font-size: 12px;
  word-break: break-word;
}
.assistant__schedules-form {
  margin-bottom: 16px;
  padding: 12px;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
  background: #fafafa;
}
.assistant__schedules-form-title {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
}
.assistant__schedules-label {
  display: block;
  margin: 8px 0 4px;
  font-size: 12px;
  color: #52525b;
}
.assistant__schedules-input,
.assistant__schedules-textarea,
.assistant__schedules-select {
  width: 100%;
  padding: 6px 8px;
  border: 1px solid #d4d4d8;
  border-radius: 6px;
  background: #fff;
  font-family: inherit;
  font-size: 13px;
  box-sizing: border-box;
}
.assistant__schedules-hint {
  margin: 4px 0 0;
  font-size: 11px;
  color: #71717a;
}
.assistant__schedules-checkbox {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  font-size: 13px;
}
.assistant__schedules-form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 12px;
}
.assistant__schedules-loading,
.assistant__schedules-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 16px;
  color: #71717a;
  font-size: 13px;
}
.assistant__schedules-list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.assistant__schedules-item {
  margin-bottom: 10px;
  padding: 10px;
  border: 1px solid #e4e4e7;
  border-radius: 8px;
  background: #fff;
}
.assistant__schedules-item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.assistant__schedules-item-name {
  overflow: hidden;
  font-weight: 600;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.assistant__schedules-status {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: 999px;
  background: #e4e4e7;
  color: #3f3f46;
  font-size: 11px;
}
.assistant__schedules-status--enabled,
.assistant__schedules-status--success {
  background: #dcfce7;
  color: #166534;
}
.assistant__schedules-status--disabled {
  background: #e4e4e7;
  color: #52525b;
}
.assistant__schedules-status--error {
  background: #fee2e2;
  color: #991b1b;
}
.assistant__schedules-prompt {
  margin: 6px 0;
  color: #3f3f46;
  font-size: 12px;
  line-height: 1.4;
  white-space: pre-wrap;
  word-break: break-word;
}
.assistant__schedules-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.assistant__schedules-meta-row {
  display: flex;
  gap: 8px;
  font-size: 12px;
}
.assistant__schedules-meta-label {
  color: #71717a;
  white-space: nowrap;
}
.assistant__schedules-meta-value {
  color: #18181b;
  word-break: break-word;
}
.assistant__schedules-meta-row .assistant__schedules-meta-label {
  min-width: 110px;
}
.assistant__schedules-result {
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px solid #f4f4f5;
}
.assistant__schedules-result-header {
  display: flex;
  align-items: center;
  gap: 6px;
}
.assistant__schedules-result-text {
  margin: 4px 0 0;
  color: #3f3f46;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-word;
}
.assistant__schedules-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}
</style>

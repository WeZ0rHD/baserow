<template>
  <div class="audit-logs">
    <h2 class="audit-logs__title">{{ $t('auditLogs.title') }}</h2>
    <p class="audit-logs__description">{{ $t('auditLogs.description') }}</p>
    <div v-if="loading && entries.length === 0" class="loading"></div>
    <table v-else-if="entries.length" class="audit-logs__table">
      <thead>
        <tr>
          <th>{{ $t('auditLogs.user') }}</th>
          <th>{{ $t('auditLogs.action') }}</th>
          <th>{{ $t('auditLogs.date') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="entry in entries" :key="entry.id">
          <td>{{ entry.user ? entry.user.name : '-' }}</td>
          <td>{{ entry.type }}</td>
          <td>{{ formatDate(entry.created_on) }}</td>
        </tr>
      </tbody>
    </table>
    <div v-else class="audit-logs__empty">{{ $t('auditLogs.empty') }}</div>
    <Button
      v-if="hasMore"
      :loading="loading"
      class="margin-top-2"
      @click="loadMore"
    >
      {{ $t('auditLogs.loadMore') }}
    </Button>
  </div>
</template>

<script>
import AuditLogsService from '@baserow/modules/core/services/auditLogs'
import { notifyIf } from '@baserow/modules/core/utils/error'

const PAGE_SIZE = 50

export default {
  name: 'AuditLogsWorkspaceSettings',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      entries: [],
      loading: false,
      offset: 0,
      hasMore: true,
    }
  },
  async mounted() {
    await this.fetchEntries()
  },
  methods: {
    async fetchEntries() {
      this.loading = true
      try {
        const { data } = await AuditLogsService(this.$client).fetchAll(
          this.workspace.id,
          { limit: PAGE_SIZE, offset: this.offset }
        )
        this.entries = this.entries.concat(data)
        this.offset += data.length
        this.hasMore = data.length === PAGE_SIZE
      } catch (error) {
        notifyIf(error, 'workspace')
      } finally {
        this.loading = false
      }
    },
    loadMore() {
      this.fetchEntries()
    },
    formatDate(value) {
      return new Date(value).toLocaleString(
        this.$i18n ? this.$i18n.locale : 'en'
      )
    },
  },
}
</script>

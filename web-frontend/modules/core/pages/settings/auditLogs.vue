<template>
  <AuditLogsWorkspaceSettings v-if="workspace" :workspace="workspace" />
</template>

<script>
import AuditLogsWorkspaceSettings from '@baserow/modules/core/components/workspace/AuditLogsWorkspaceSettings'

export default {
  name: 'AuditLogsSettingsPage',
  components: { AuditLogsWorkspaceSettings },
  computed: {
    workspace() {
      const workspaceId = parseInt(this.$route.params.workspaceId)
      return this.$store.getters['workspace/get'](workspaceId)
    },
  },
}
</script>

<template>
  <McpToolsWorkspaceSettings v-if="workspace" :workspace="workspace" />
</template>

<script>
import McpToolsWorkspaceSettings from '@baserow/modules/core/components/workspace/McpToolsWorkspaceSettings'

export default {
  name: 'McpSettingsPage',
  components: { McpToolsWorkspaceSettings },
  computed: {
    workspace() {
      const workspaceId = parseInt(this.$route.params.workspaceId)
      return this.$store.getters['workspace/get'](workspaceId)
    },
  },
}
</script>

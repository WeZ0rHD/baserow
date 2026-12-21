<template>
  <SSOWorkspaceSettings v-if="workspace" :workspace="workspace" />
</template>

<script>
import SSOWorkspaceSettings from '@baserow/modules/core/components/workspace/SSOWorkspaceSettings'

export default {
  name: 'SSOSettingsPage',
  components: { SSOWorkspaceSettings },
  computed: {
    workspace() {
      const workspaceId = parseInt(this.$route.params.workspaceId)
      return this.$store.getters['workspace/get'](workspaceId)
    },
  },
}
</script>

<template>
  <RolesWorkspaceSettings v-if="workspace" :workspace="workspace" />
</template>

<script>
import RolesWorkspaceSettings from '@baserow/modules/core/components/workspace/RolesWorkspaceSettings'

export default {
  name: 'RolesSettingsPage',
  components: { RolesWorkspaceSettings },
  computed: {
    workspace() {
      const workspaceId = parseInt(this.$route.params.workspaceId)
      return this.$store.getters['workspace/get'](workspaceId)
    },
  },
}
</script>

<template>
  <BrandingWorkspaceSettings v-if="workspace" :workspace="workspace" />
</template>

<script>
import BrandingWorkspaceSettings from '@baserow/modules/core/components/workspace/BrandingWorkspaceSettings'

export default {
  name: 'BrandingSettingsPage',
  components: { BrandingWorkspaceSettings },
  computed: {
    workspace() {
      const workspaceId = parseInt(this.$route.params.workspaceId)
      return this.$store.getters['workspace/get'](workspaceId)
    },
  },
}
</script>

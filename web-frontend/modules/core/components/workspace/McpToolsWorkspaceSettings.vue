<template>
  <div class="mcp-tools">
    <h2 class="mcp-tools__title">{{ $t('mcpTools.title') }}</h2>
    <p class="mcp-tools__description">{{ $t('mcpTools.description') }}</p>
    <div v-if="loading" class="loading"></div>
    <template v-else>
      <div
        v-for="endpoint in endpoints"
        :key="endpoint.id"
        class="mcp-tools__endpoint"
      >
        <h3 class="mcp-tools__endpoint-name">{{ endpoint.name }}</h3>
        <div class="mcp-tools__tools">
          <div
            v-for="tool in endpoint.available_tools"
            :key="tool"
            class="mcp-tools__tool"
          >
            <Checkbox
              :checked="isEnabled(endpoint, tool)"
              @input="toggle(endpoint, tool, $event)"
              >{{ tool }}</Checkbox
            >
          </div>
        </div>
      </div>
      <div v-if="endpoints.length === 0" class="mcp-tools__empty">
        {{ $t('mcpTools.empty') }}
      </div>
    </template>
  </div>
</template>

<script>
import McpService from '@baserow/modules/core/services/mcp'
import { notifyIf } from '@baserow/modules/core/utils/error'

export default {
  name: 'McpToolsWorkspaceSettings',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      endpoints: [],
      loading: true,
    }
  },
  async mounted() {
    try {
      const { data } = await McpService(this.$client).fetchAllEndpoints()
      this.endpoints = data.filter(
        (endpoint) => endpoint.workspace_id === this.workspace.id
      )
    } catch (error) {
      notifyIf(error, 'workspace')
    } finally {
      this.loading = false
    }
  },
  methods: {
    isEnabled(endpoint, tool) {
      return (endpoint.enabled_tools || []).includes(tool)
    },
    async toggle(endpoint, tool, enabled) {
      const tools = new Set(endpoint.enabled_tools || [])
      if (enabled) {
        tools.add(tool)
      } else {
        tools.delete(tool)
      }
      try {
        const { data } = await McpService(this.$client).updateEndpoint(
          endpoint.id,
          { name: endpoint.name, enabled_tools: [...tools] }
        )
        endpoint.enabled_tools = data.enabled_tools
      } catch (error) {
        notifyIf(error, 'workspace')
      }
    },
  },
}
</script>

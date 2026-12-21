<template>
  <div class="workspace-branding">
    <h2 class="workspace-branding__title">{{ $t('workspaceBranding.title') }}</h2>
    <p class="workspace-branding__description">
      {{ $t('workspaceBranding.description') }}
    </p>
    <div v-if="loading" class="loading"></div>
    <template v-else>
      <div v-if="logo" class="workspace-branding__logo">
        <img :src="logo.url" :alt="logo.name" />
      </div>
      <div v-else class="workspace-branding__empty">
        {{ $t('workspaceBranding.noLogo') }}
      </div>
      <div class="workspace-branding__actions">
        <input
          ref="fileInput"
          type="file"
          accept="image/*"
          class="hidden"
          @change="onFileSelected"
        />
        <Button
          type="secondary"
          :loading="saving"
          @click="$refs.fileInput.click()"
        >
          {{ $t('workspaceBranding.upload') }}
        </Button>
        <Button
          v-if="logo"
          type="secondary"
          :disabled="saving"
          class="margin-left-1"
          @click="removeLogo"
        >
          {{ $t('workspaceBranding.remove') }}
        </Button>
      </div>
    </template>
  </div>
</template>

<script>
import WorkspaceBrandingService from '@baserow/modules/core/services/workspaceBranding'
import UserFileService from '@baserow/modules/core/services/userFile'
import { notifyIf } from '@baserow/modules/core/utils/error'

export default {
  name: 'BrandingWorkspaceSettings',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      logo: null,
      loading: true,
      saving: false,
    }
  },
  async mounted() {
    try {
      const { data } = await WorkspaceBrandingService(this.$client).fetch(
        this.workspace.id
      )
      this.logo = data.logo
    } catch (error) {
      notifyIf(error, 'workspace')
    } finally {
      this.loading = false
    }
  },
  methods: {
    async onFileSelected(event) {
      const file = event.target.files[0]
      if (!file) {
        return
      }
      this.saving = true
      try {
        const { data: uploaded } = await UserFileService(
          this.$client
        ).uploadFile(file)
        const { data } = await WorkspaceBrandingService(this.$client).update(
          this.workspace.id,
          { logo_file_name: uploaded.name }
        )
        this.logo = data.logo
      } catch (error) {
        notifyIf(error, 'workspace')
      } finally {
        this.saving = false
        event.target.value = ''
      }
    },
    async removeLogo() {
      this.saving = true
      try {
        const { data } = await WorkspaceBrandingService(this.$client).update(
          this.workspace.id,
          { logo_file_id: null }
        )
        this.logo = data.logo
      } catch (error) {
        notifyIf(error, 'workspace')
      } finally {
        this.saving = false
      }
    },
  },
}
</script>

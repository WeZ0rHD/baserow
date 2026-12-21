<template>
  <div class="sso-redirect">
    <div class="loading"></div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import SSOService from '@baserow/modules/core/services/sso'

const route = useRoute()
const router = useRouter()
const { $client } = useNuxtApp()

onMounted(async () => {
  try {
    const redirectUri = `${window.location.origin}/sso/callback`
    const { data } = await SSOService($client).authorize(
      route.params.workspaceId,
      redirectUri
    )
    window.location.href = data.authorization_url
  } catch (error) {
    router.push({ name: 'login' })
  }
})
</script>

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
const { $client, $store } = useNuxtApp()

onMounted(async () => {
  try {
    const redirectUri = `${window.location.origin}/sso/callback`
    const { data } = await SSOService($client).callback({
      code: route.query.code,
      state: route.query.state,
      redirect_uri: redirectUri,
    })
    await $store.dispatch('auth/loginWithData', { data })
    router.push({ name: 'dashboard' })
  } catch (error) {
    router.push({ name: 'login' })
  }
})
</script>

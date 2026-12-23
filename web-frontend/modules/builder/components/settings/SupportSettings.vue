<template>
  <div class="support-settings">
    <h2 class="box__title">{{ $t('supportSettings.title') }}</h2>
    <p class="support-settings__description">
      {{ $t('supportSettings.description') }}
    </p>
    <FormInput
      v-model="query"
      :placeholder="$t('supportSettings.searchPlaceholder')"
      class="margin-bottom-2"
    />
    <div v-if="filteredChapters.length === 0" class="support-settings__empty">
      {{ $t('supportSettings.noResults') }}
    </div>
    <div
      v-for="chapter in filteredChapters"
      :key="chapter.id"
      class="support-settings__chapter margin-bottom-1"
    >
      <a class="support-settings__chapter-title" @click="toggle(chapter.id)">
        <i
          :class="
            openChapter === chapter.id
              ? 'iconoir-nav-arrow-down'
              : 'iconoir-nav-arrow-right'
          "
        ></i>
        {{ chapter.title }}
      </a>
      <p v-show="openChapter === chapter.id" class="support-settings__content">
        {{ chapter.content }}
      </p>
    </div>
  </div>
</template>

<script>
import { searchChapters } from '@baserow/modules/core/utils/support'

// Each chapter is a section of the in-app help, identified by its i18n key.
export const SUPPORT_CHAPTER_KEYS = [
  'gettingStarted',
  'dataSources',
  'views',
  'webhooks',
  'permissions',
  'dates',
  'customCode',
]

export default {
  name: 'SupportSettings',
  props: {
    builder: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      query: '',
      openChapter: null,
    }
  },
  computed: {
    chapters() {
      return SUPPORT_CHAPTER_KEYS.map((key) => ({
        id: key,
        title: this.$t(`supportSettings.chapters.${key}.title`),
        content: this.$t(`supportSettings.chapters.${key}.content`),
        keywords: this.$t(`supportSettings.chapters.${key}.keywords`),
      }))
    },
    filteredChapters() {
      return searchChapters(this.chapters, this.query)
    },
  },
  methods: {
    toggle(id) {
      this.openChapter = this.openChapter === id ? null : id
    },
  },
}
</script>

<style scoped>
.support-settings__chapter-title {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  font-weight: 500;
}

.support-settings__content {
  margin-left: 24px;
  white-space: pre-line;
}
</style>

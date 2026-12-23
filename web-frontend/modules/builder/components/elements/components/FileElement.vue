<template>
  <div class="file-element">
    <a
      v-if="fileSource"
      :href="fileSource"
      class="file-element__link"
      target="_blank"
      rel="noopener noreferrer"
    >
      {{ linkLabel }}
    </a>
    <span v-else class="file-element__empty">
      {{ mode === 'editing' ? $t('fileElement.emptyValue') : '' }}
    </span>
  </div>
</template>

<script>
import element from '@baserow/modules/builder/mixins/element'
import { FILE_SOURCE_TYPES } from '@baserow/modules/builder/enums'
import { ensureString } from '@baserow/modules/core/utils/validator'

export default {
  name: 'FileElement',
  mixins: [element],
  props: {
    /**
     * @type {Object}
     * @property {string} file_source_type - If the file is uploaded or has a url
     * @property {Object} file - The file uploaded (optional)
     * @property {string} file_url - The url of the file source (optional)
     * @property {string} label - The text displayed for the link
     */
    element: {
      type: Object,
      required: true,
    },
  },
  computed: {
    fileSource() {
      return this.element.file_source_type === FILE_SOURCE_TYPES.UPLOAD
        ? this.element.file?.url
        : this.resolvedURL
    },
    resolvedURL() {
      return ensureString(this.resolveFormula(this.element.file_url))
    },
    resolvedLabel() {
      return ensureString(this.resolveFormula(this.element.label))
    },
    linkLabel() {
      if (this.resolvedLabel) {
        return this.resolvedLabel
      }
      if (this.element.file?.name) {
        return this.element.file.name
      }
      return this.$t('fileElement.download')
    },
  },
}
</script>

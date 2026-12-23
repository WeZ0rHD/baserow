<template>
  <form @submit.prevent @keydown.enter.prevent>
    <FormGroup
      class="margin-bottom-2"
      required
      small-label
      :label="$t('fileElementForm.sourceTypeLabel')"
    >
      <RadioGroup
        v-model="values.file_source_type"
        :options="fileSourceTypeOptions"
        type="button"
      >
      </RadioGroup>
    </FormGroup>
    <FormGroup
      v-if="values.file_source_type === FILE_SOURCE_TYPES.UPLOAD"
      class="margin-bottom-2"
    >
      <Button
        v-if="values.file === null"
        type="upload"
        @click="openFileUploadModal"
      >
        {{ $t('fileElementForm.uploadFileButton') }}
      </Button>

      <Thumbnail
        v-else
        removable
        :src="values.file.url"
        @remove="values.file = null"
      />
      <UserFilesModal
        ref="userFilesModal"
        :multiple-files="false"
        @uploaded="fileUploaded"
      />
    </FormGroup>
    <FormGroup
      v-if="values.file_source_type === FILE_SOURCE_TYPES.URL"
      class="margin-bottom-2"
      :helper-text="$t('fileElementForm.urlWarning')"
      small-label
    >
      <InjectedFormulaInput
        v-model="values.file_url"
        :placeholder="$t('elementForms.urlInputPlaceholder')"
      />
    </FormGroup>
    <FormGroup
      class="margin-bottom-2"
      :label="$t('fileElementForm.labelTitle')"
      :helper-text="$t('fileElementForm.labelDescription')"
      small-label
    >
      <InjectedFormulaInput
        v-model="values.label"
        :placeholder="$t('elementForms.textInputPlaceholder')"
      />
    </FormGroup>
  </form>
</template>

<script>
import { FILE_SOURCE_TYPES } from '@baserow/modules/builder/enums'
import UserFilesModal from '@baserow/modules/core/components/files/UserFilesModal'
import { UploadFileUserFileUploadType } from '@baserow/modules/core/userFileUploadTypes'
import InjectedFormulaInput from '@baserow/modules/core/components/formula/InjectedFormulaInput'
import elementForm from '@baserow/modules/builder/mixins/elementForm'

export default {
  name: 'FileElementForm',
  components: {
    InjectedFormulaInput,
    UserFilesModal,
  },
  mixins: [elementForm],
  data() {
    return {
      allowedValues: [
        'file_source_type',
        'file',
        'file_url',
        'label',
      ],
      values: {
        file_source_type: FILE_SOURCE_TYPES.UPLOAD,
        file: null,
        file_url: {},
        label: {},
      },
    }
  },
  computed: {
    FILE_SOURCE_TYPES() {
      return FILE_SOURCE_TYPES
    },
    fileSourceTypeOptions() {
      return [
        {
          label: this.$t('fileElementForm.fileSourceTypeUpload'),
          value: FILE_SOURCE_TYPES.UPLOAD,
        },
        {
          label: this.$t('fileElementForm.fileSourceTypeURL'),
          value: FILE_SOURCE_TYPES.URL,
        },
      ]
    },
  },
  methods: {
    openFileUploadModal() {
      this.$refs.userFilesModal.show(UploadFileUserFileUploadType.getType())
    },
    fileUploaded([file]) {
      this.values.file = file
      this.$refs.userFilesModal.hide()
    },
  },
}
</script>

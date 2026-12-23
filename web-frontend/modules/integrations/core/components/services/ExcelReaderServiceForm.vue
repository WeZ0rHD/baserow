<template>
  <form @submit.prevent>
    <FormGroup
      class="margin-bottom-2"
      :label="$t('excelReaderServiceForm.file')"
      small-label
    >
      <Button
        v-if="values.file === null"
        type="upload"
        @click="openFileUploadModal"
      >
        {{ $t('excelReaderServiceForm.uploadFileButton') }}
      </Button>
      <div v-else class="excel-reader-service-form__file">
        <span>{{ values.file.original_name || values.file.name }}</span>
        <a @click="values.file = null">
          <i class="iconoir-bin"></i>
        </a>
      </div>
      <UserFilesModal
        ref="userFilesModal"
        :multiple-files="false"
        @uploaded="fileUploaded"
      />
    </FormGroup>
    <FormGroup
      class="margin-bottom-2"
      :label="$t('excelReaderServiceForm.sheetName')"
      :helper-text="$t('excelReaderServiceForm.sheetNameHelper')"
      small-label
    >
      <InjectedFormulaInput
        v-model="values.sheet_name"
        :placeholder="$t('excelReaderServiceForm.sheetNamePlaceholder')"
      />
    </FormGroup>
  </form>
</template>

<script>
import form from '@baserow/modules/core/mixins/form'
import InjectedFormulaInput from '@baserow/modules/core/components/formula/InjectedFormulaInput'
import UserFilesModal from '@baserow/modules/core/components/files/UserFilesModal'
import { UploadFileUserFileUploadType } from '@baserow/modules/core/userFileUploadTypes'
import { useVuelidate } from '@vuelidate/core'

export default {
  name: 'ExcelReaderServiceForm',
  components: { InjectedFormulaInput, UserFilesModal },
  mixins: [form],
  setup() {
    return { v$: useVuelidate() }
  },
  data() {
    return {
      allowedValues: ['file', 'sheet_name'],
      values: {
        file: null,
        sheet_name: {},
      },
    }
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
  validations() {
    return {
      values: {
        file: {},
        sheet_name: {},
      },
    }
  },
}
</script>

<style scoped>
.excel-reader-service-form__file {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>

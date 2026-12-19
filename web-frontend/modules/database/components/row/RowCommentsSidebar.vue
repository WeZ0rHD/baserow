<template>
  <div class="row-comments">
    <div v-if="!loaded && loading" class="loading-absolute-center" />
    <template v-else>
      <div class="row-comments__list">
        <div
          v-for="comment in items"
          :key="comment.id"
          class="row-comments__item"
        >
          <div class="row-comments__item-header">
            <span class="row-comments__author">
              {{ comment.user ? comment.user.name : '' }}
            </span>
            <span class="row-comments__date">
              {{ formatDate(comment.created_on) }}
            </span>
            <template v-if="canModify(comment)">
              <a
                class="row-comments__action"
                :title="$t('rowComments.edit')"
                @click="startEdit(comment)"
              >
                <i class="iconoir-edit-pencil"></i>
              </a>
              <a
                class="row-comments__action"
                :title="$t('rowComments.delete')"
                @click="remove(comment)"
              >
                <i class="iconoir-bin"></i>
              </a>
            </template>
          </div>
          <div v-if="editingId !== comment.id" class="row-comments__message">
            {{ comment.message }}
          </div>
          <div v-else class="row-comments__edit">
            <textarea v-model="editingMessage" class="row-comments__textarea" />
            <div class="row-comments__edit-actions">
              <Button size="small" @click="cancelEdit">
                {{ $t('rowComments.cancel') }}
              </Button>
              <Button
                type="primary"
                size="small"
                :disabled="!editingMessage.trim()"
                @click="saveEdit(comment)"
              >
                {{ $t('rowComments.save') }}
              </Button>
            </div>
          </div>
        </div>
        <div v-if="items.length === 0" class="row-comments__empty">
          <i class="row-comments__empty-icon iconoir-chat-bubble-empty"></i>
          <div class="row-comments__empty-text">
            {{ $t('rowComments.empty') }}
          </div>
        </div>
      </div>
      <div class="row-comments__new">
        <Dropdown
          v-model="mentionedUserIds"
          :multiple="true"
          :placeholder="$t('rowComments.mention')"
          class="dropdown--tiny margin-bottom-1"
        >
          <DropdownItem
            v-for="member in workspaceMembers"
            :key="member.id"
            :name="member.name"
            :value="member.id"
          ></DropdownItem>
        </Dropdown>
        <textarea
          v-model="newMessage"
          class="row-comments__textarea"
          :placeholder="$t('rowComments.placeholder')"
          @keydown.enter.exact.prevent="submit"
        />
        <div class="row-comments__new-actions">
          <Button
            type="primary"
            size="small"
            :disabled="!newMessage.trim() || creating"
            @click="submit"
          >
            {{ $t('rowComments.submit') }}
          </Button>
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import { mapGetters } from 'vuex'

import { notifyIf } from '@baserow/modules/core/utils/error'

export default {
  name: 'RowCommentsSidebar',
  props: {
    database: {
      type: Object,
      required: true,
    },
    table: {
      type: Object,
      required: true,
    },
    row: {
      type: Object,
      required: true,
    },
  },
  data() {
    return {
      newMessage: '',
      mentionedUserIds: [],
      creating: false,
      editingId: null,
      editingMessage: '',
    }
  },
  computed: {
    ...mapGetters({
      items: 'rowComments/getItems',
      loading: 'rowComments/getLoading',
      loaded: 'rowComments/getLoaded',
    }),
    currentUserId() {
      return this.$store.getters['auth/getUserId']
    },
    workspaceMembers() {
      const workspace = this.$store.getters['workspace/get'](
        this.database.workspace.id
      )
      if (!workspace || !workspace.users) {
        return []
      }
      return workspace.users
        .filter((member) => member.user_id !== this.currentUserId)
        .map((member) => ({ id: member.user_id, name: member.name }))
    },
  },
  watch: {
    row() {
      this.initialLoad()
    },
  },
  async created() {
    await this.initialLoad()
  },
  methods: {
    async initialLoad() {
      if (!Number.isInteger(this.row.id)) {
        return
      }
      try {
        await this.$store.dispatch('rowComments/fetchAll', {
          tableId: this.table.id,
          rowId: this.row.id,
        })
      } catch (error) {
        notifyIf(error, 'application')
      }
    },
    canModify(comment) {
      return comment.user !== null && comment.user.id === this.currentUserId
    },
    formatDate(value) {
      const date = new Date(value)
      return date.toLocaleString(this.$i18n ? this.$i18n.locale : 'en', {
        dateStyle: 'short',
        timeStyle: 'short',
      })
    },
    async submit() {
      const message = this.newMessage.trim()
      if (message === '' || this.creating) {
        return
      }
      this.creating = true
      try {
        await this.$store.dispatch('rowComments/create', {
          tableId: this.table.id,
          rowId: this.row.id,
          message,
          mentionedUserIds: this.mentionedUserIds,
        })
        this.newMessage = ''
        this.mentionedUserIds = []
      } catch (error) {
        notifyIf(error, 'application')
      } finally {
        this.creating = false
      }
    },
    startEdit(comment) {
      this.editingId = comment.id
      this.editingMessage = comment.message
    },
    cancelEdit() {
      this.editingId = null
      this.editingMessage = ''
    },
    async saveEdit(comment) {
      const message = this.editingMessage.trim()
      if (message === '') {
        return
      }
      try {
        await this.$store.dispatch('rowComments/update', {
          tableId: this.table.id,
          rowId: this.row.id,
          commentId: comment.id,
          message,
        })
        this.cancelEdit()
      } catch (error) {
        notifyIf(error, 'application')
      }
    },
    async remove(comment) {
      try {
        await this.$store.dispatch('rowComments/delete', {
          tableId: this.table.id,
          rowId: this.row.id,
          commentId: comment.id,
        })
      } catch (error) {
        notifyIf(error, 'application')
      }
    },
  },
}
</script>

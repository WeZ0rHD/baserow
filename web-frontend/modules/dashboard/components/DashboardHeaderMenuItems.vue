<template>
  <div class="header__filter">
    <li class="header__filter-item">
      <a v-if="canEdit" class="header__filter-link" @click="toggleEditMode">
        <i class="header__filter-icon iconoir-edit"></i>
        <span class="header__filter-name">{{
          $t('dashboardHeaderMenuItems.editMode')
        }}</span>
      </a>
    </li>
    <DashboardFiltersContext :store-prefix="storePrefix" />
    <li v-if="canEdit" class="header__filter-item">
      <a
        ref="shareLink"
        class="header__filter-link"
        @click="
          $refs.shareContext.toggle($refs.shareLink, 'bottom', 'left', 4)
        "
      >
        <i class="header__filter-icon iconoir-share-ios"></i>
        <span class="header__filter-name">{{
          $t('dashboardHeaderMenuItems.share')
        }}</span>
      </a>
      <Context ref="shareContext">
        <div class="dashboard-share-context">
          <div class="dashboard-share-context__row">
            <Checkbox :checked="dashboard.public" @input="updatePublic($event)">
              {{ $t('dashboardHeaderMenuItems.publicLink') }}
            </Checkbox>
          </div>
          <div v-if="dashboard.public" class="dashboard-share-context__link">
            <input
              class="dashboard-share-context__input"
              readonly
              :value="publicUrl"
            />
            <Button size="small" @click="copyLink">{{
              $t('dashboardHeaderMenuItems.copyLink')
            }}</Button>
          </div>
        </div>
      </Context>
    </li>
  </div>
</template>

<script>
import { notifyIf } from '@baserow/modules/core/utils/error'
import DashboardFiltersContext from '@baserow/modules/dashboard/components/DashboardFiltersContext'

export default {
  name: 'DashboardHeaderMenuItems',
  components: { DashboardFiltersContext },
  props: {
    dashboard: {
      type: Object,
      required: true,
    },
    storePrefix: {
      type: String,
      required: false,
      default: '',
    },
  },
  computed: {
    canEdit() {
      return this.$hasPermission(
        'application.update',
        this.dashboard,
        this.dashboard.workspace.id
      )
    },
    publicUrl() {
      if (typeof window === 'undefined') {
        return ''
      }
      return `${window.location.origin}/public/dashboard/${this.dashboard.slug}`
    },
  },
  methods: {
    toggleEditMode() {
      this.$store.dispatch(
        this.storePrefix + `dashboardApplication/toggleEditMode`
      )
    },
    async updatePublic(value) {
      try {
        await this.$store.dispatch('application/update', {
          application: this.dashboard,
          values: { public: value },
        })
      } catch (error) {
        notifyIf(error, 'application')
      }
    },
    async copyLink() {
      try {
        await navigator.clipboard.writeText(this.publicUrl)
      } catch (error) {
        // Clipboard can be unavailable; the link stays selectable in the input.
      }
    },
  },
}
</script>

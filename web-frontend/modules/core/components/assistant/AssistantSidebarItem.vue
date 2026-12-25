<template>
  <li class="tree__item kuma-sidebar-item">
    <div class="tree__action">
      <a href="#" class="tree__link" @click.prevent="toggleRightSidebar">
        <i class="tree__icon iconoir-sparks"></i>
        <span class="tree__link-text">{{ $t('kuma.title') }}</span>
        <i
          v-show="rightSidebarOpen"
          class="tree__icon-right iconoir-view-columns-3"
        ></i>
      </a>
    </div>
  </li>
</template>

<script>
export default {
  name: 'KumaSidebarItem',
  props: {
    workspace: {
      type: Object,
      required: true,
    },
    rightSidebarOpen: {
      type: Boolean,
      required: false,
      default: false,
    },
  },
  methods: {
    toggleRightSidebar() {
      this.$bus.$emit('toggle-right-sidebar')
    },
  },
}
</script>

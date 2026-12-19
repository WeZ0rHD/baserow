<template>
  <div class="row-decorator" :class="value ? 'background-color--' + value : ''">
    <slot></slot>
  </div>
</template>

<script>
export default {
  name: 'RowDecorator',
  props: {
    /**
     * The color name provided by the value provider, for example `blue`.
     */
    value: {
      type: String,
      required: false,
      default: null,
    },
  },
}
</script>

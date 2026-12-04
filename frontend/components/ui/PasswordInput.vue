<script setup lang="ts">
// Campo de contraseña con «ojito» para ver lo que se escribe. Los atributos
// (required, minlength, placeholder, autocomplete, class…) van al input.
defineOptions({ inheritAttrs: false });
const model = defineModel<string>({ default: "" });
const visible = ref(false);
</script>

<template>
  <div class="relative">
    <input v-model="model" v-bind="$attrs" :type="visible ? 'text' : 'password'" class="field !pr-12" autocapitalize="off" spellcheck="false" />
    <button
      type="button"
      class="absolute inset-y-0 right-0 flex w-12 items-center justify-center text-muted hover:text-gold"
      :aria-label="visible ? 'Ocultar contraseña' : 'Mostrar contraseña'"
      :aria-pressed="visible"
      @click="visible = !visible"
    >
      <AppIcon :name="visible ? 'eye-off' : 'eye'" :size="18" />
    </button>
  </div>
</template>

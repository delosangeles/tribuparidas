<script setup lang="ts">
import type { Installment } from "~/types/prestamos";
import { INSTALLMENT_STATUS } from "~/utils/loans";
import { formatCOP } from "~/utils/treasury";

defineProps<{ installments: Installment[]; editable?: boolean }>();
/** Fechas cambiadas, por número de cuota (solo si `editable`). */
const dates = defineModel<Record<number, string>>("dates", { default: () => ({}) });
</script>

<template>
  <!-- Lista y no tabla: en el celular se debe ver el estado de cada cuota sin deslizar. -->
  <ul class="divide-y divide-line rounded-xl2 border border-line bg-white text-sm">
    <li v-for="item in installments" :key="item.id" class="grid grid-cols-2 gap-x-3 gap-y-2 px-4 py-3 sm:grid-cols-[1.3fr_1fr_1fr_1fr]">
      <div class="text-ink">
        <p class="text-xs text-muted">Cuota {{ item.number }} · debe pagarse</p>
        <input
          v-if="editable"
          type="date"
          class="field !py-1"
          :aria-label="`Fecha de la cuota ${item.number}`"
          :value="dates[item.number] ?? item.due_date"
          @input="dates = { ...dates, [item.number]: ($event.target as HTMLInputElement).value }"
        />
        <p v-else>{{ item.due_date }}</p>
      </div>
      <div class="text-right text-ink sm:text-left">
        <p class="text-xs text-muted">Valor</p>
        <p class="font-semibold">{{ formatCOP(item.amount) }}</p>
        <p v-if="item.interest" class="text-xs text-muted">interés {{ formatCOP(item.interest) }}</p>
      </div>
      <div class="text-ink">
        <p class="text-xs text-muted">Falta</p>
        <p>{{ formatCOP(item.missing) }}</p>
      </div>
      <div class="text-right">
        <span class="inline-block rounded-full px-2.5 py-1 text-xs font-medium" :class="INSTALLMENT_STATUS[item.status].cls">{{ INSTALLMENT_STATUS[item.status].label }}</span>
        <p v-if="item.paid_on" class="mt-1 text-xs text-muted">pagada el {{ item.paid_on }}</p>
        <p v-if="item.days_late" class="text-xs text-rose-500">{{ item.days_late }} días de atraso</p>
      </div>
    </li>
  </ul>
</template>

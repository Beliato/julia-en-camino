<script setup lang="ts">
/** Las tarjetas escritas a mano que llegaron con los regalos.
 *
 * Es una galería y no una lista: lo que importa es la letra, no los
 * datos. Por eso la foto manda el tamaño y el nombre y el mensaje van
 * debajo, en chico.
 *
 * Privada a propósito: son mensajes que les escribieron a ellos.
 */
definePageMeta({ middleware: 'auth' })

const tarjetas = useTarjetasStore()
const regalos = useRegalosStore()
const toast = useToast()

const subiendo = ref(false)
const filtro = ref('')
const editando = ref<number | null>(null)
const aBorrar = ref<number | null>(null)
const ampliada = ref<string | null>(null)

const borrador = reactive({ persona: '', mensaje: '' })

onMounted(async () => {
  await Promise.all([
    tarjetas.fetchAll(),
    tarjetas.fetchPersonas(),
    // Quienes ya figuran en los regalos: casi siempre son los mismos que
    // escribieron las tarjetas, así que no hay que teclear el nombre.
    regalos.fetchPersonas(),
  ])
})

/** Nombres ya usados, de las dos fuentes y sin repetir: quien escribió
 *  una tarjeta suele ser alguien que ya figura en los regalos. */
const conocidas = computed(() =>
  [...new Set([...tarjetas.personas, ...regalos.personas])].sort(),
)

/** Mismo patrón que el modal de registrar regalo: chips que se tocan,
 *  filtradas por lo que se va escribiendo. */
const sugerencias = computed(() => {
  const q = borrador.persona.trim().toLowerCase()
  if (!q) return conocidas.value.slice(0, 6)
  return conocidas.value
    .filter((p) => p.toLowerCase().includes(q) && p.toLowerCase() !== q)
    .slice(0, 6)
})

const visibles = computed(() => {
  const q = filtro.value.trim().toLowerCase()
  if (!q) return tarjetas.tarjetas
  return tarjetas.tarjetas.filter(
    (t) =>
      t.persona.toLowerCase().includes(q) ||
      (t.mensaje ?? '').toLowerCase().includes(q),
  )
})

const sinFirmar = computed(
  () => tarjetas.tarjetas.filter((t) => !t.persona).length,
)

async function onFoto(file: File) {
  subiendo.value = true
  try {
    const creada = await tarjetas.subir(file)
    // Se abre de una para escribir de quién es, que es el dato que se
    // pierde si no se anota en el momento.
    abrirEdicion(creada.id)
    toast.add({ title: 'Tarjeta guardada', color: 'green' })
  } catch {
    toast.add({
      title: 'No se pudo subir la tarjeta',
      description: 'Solo jpeg/png/webp de hasta 5 MB (requiere R2 configurado).',
      color: 'red',
    })
  } finally {
    subiendo.value = false
  }
}

function abrirEdicion(id: number) {
  const t = tarjetas.tarjetas.find((x) => x.id === id)
  if (!t) return
  borrador.persona = t.persona
  borrador.mensaje = t.mensaje ?? ''
  editando.value = id
}

async function guardar() {
  if (editando.value === null) return
  try {
    await tarjetas.editar(editando.value, {
      persona: borrador.persona.trim(),
      mensaje: borrador.mensaje.trim(),
    })
    editando.value = null
  } catch {
    toast.add({ title: 'No se pudo guardar', color: 'red' })
  }
}

async function borrar() {
  if (aBorrar.value === null) return
  try {
    await tarjetas.eliminar(aBorrar.value)
    toast.add({ title: 'Tarjeta eliminada', color: 'green' })
  } catch {
    toast.add({ title: 'No se pudo eliminar', color: 'red' })
  } finally {
    aBorrar.value = null
  }
}

function legible(fecha: string) {
  return new Date(`${fecha}T00:00:00`).toLocaleDateString('es', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-3">
        <UButton
          variant="ghost"
          color="gray"
          icon="i-heroicons-arrow-left"
          to="/admin"
          aria-label="Volver al catálogo"
        />
        <h2 class="text-xl font-medium text-pink-800 dark:text-pink-200">
          Tarjetas
        </h2>
        <UBadge v-if="sinFirmar > 0" color="amber" variant="subtle">
          {{ sinFirmar }} sin nombre
        </UBadge>
      </div>
      <SelectorFoto
        :cargando="subiendo"
        etiqueta="Subir tarjeta"
        @seleccion="onFoto"
      />
    </div>

    <p class="max-w-prose text-sm text-gray-600 dark:text-gray-300">
      Las tarjetas que vinieron con los regalos, para que no se pierdan. Solo
      las ven ustedes.
    </p>

    <UInput
      v-if="tarjetas.tarjetas.length > 0"
      v-model="filtro"
      icon="i-heroicons-magnifying-glass"
      placeholder="Buscar por nombre o por lo que dice"
      class="max-w-sm"
    />

    <div v-if="tarjetas.cargando" class="py-16 text-center">
      <UIcon name="i-heroicons-heart" class="h-8 w-8 animate-pulse text-pink-400" />
    </div>

    <UCard v-else-if="tarjetas.tarjetas.length === 0">
      <div class="py-8 text-center">
        <p class="text-gray-600 dark:text-gray-300">
          Todavía no hay ninguna tarjeta.
        </p>
        <p class="mt-1 text-sm text-gray-500 dark:text-gray-400">
          Sacale una foto a la que te escribieron y subila acá.
        </p>
      </div>
    </UCard>

    <p
      v-else-if="visibles.length === 0"
      class="py-10 text-center text-sm text-gray-500 dark:text-gray-400"
    >
      Ninguna tarjeta coincide con esa búsqueda.
    </p>

    <!-- Galería: la foto manda, el texto acompaña. -->
    <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
      <UCard
        v-for="t in visibles"
        :key="t.id"
        :ui="{ body: { padding: 'p-3' } }"
      >
        <button
          v-if="t.imagen_url"
          type="button"
          class="block w-full"
          :aria-label="`Ver en grande la tarjeta${t.persona ? ` de ${t.persona}` : ''}`"
          @click="ampliada = t.imagen_url"
        >
          <img
            :src="t.imagen_url"
            alt=""
            loading="lazy"
            decoding="async"
            class="h-48 w-full rounded-lg object-cover"
          >
        </button>
        <FotoPlaceholder v-else alto="h-48" />

        <p class="mt-2 truncate text-sm font-medium">
          {{ t.persona || 'Sin nombre' }}
        </p>
        <p
          v-if="t.mensaje"
          class="mt-0.5 line-clamp-2 text-xs italic text-gray-600 dark:text-gray-300"
        >
          «{{ t.mensaje }}»
        </p>
        <p class="mt-1 text-xs text-gray-500 dark:text-gray-400">
          {{ legible(t.fecha) }}
        </p>

        <div class="mt-2 flex items-center gap-1">
          <UButton
            variant="ghost"
            color="gray"
            icon="i-heroicons-pencil"
            size="xs"
            :aria-label="`Editar la tarjeta${t.persona ? ` de ${t.persona}` : ''}`"
            @click="abrirEdicion(t.id)"
          />
          <UButton
            variant="ghost"
            color="gray"
            icon="i-heroicons-trash"
            size="xs"
            :aria-label="`Eliminar la tarjeta${t.persona ? ` de ${t.persona}` : ''}`"
            @click="aBorrar = t.id"
          />
        </div>
      </UCard>
    </div>

    <UModal v-if="editando !== null" :model-value="true" @update:model-value="editando = null">
      <UCard>
        <template #header>
          <h3 class="font-medium">
            ¿De quién es esta tarjeta?
          </h3>
        </template>
        <form class="space-y-3" @submit.prevent="guardar">
          <UFormGroup
            label="Quién la escribió"
            help="Podés dejarlo vacío si la tarjeta no va firmada."
          >
            <UInput v-model="borrador.persona" placeholder="Tía Ana" />
            <div v-if="sugerencias.length > 0" class="mt-2 flex flex-wrap gap-1">
              <UButton
                v-for="s in sugerencias"
                :key="s"
                size="xs"
                variant="soft"
                color="pink"
                @click="borrador.persona = s"
              >
                {{ s }}
              </UButton>
            </div>
          </UFormGroup>
          <UFormGroup
            label="Lo que dice"
            help="Opcional. Sirve para buscarla después y para cuando la letra cueste leerla."
          >
            <UTextarea
              v-model="borrador.mensaje"
              :rows="4"
              placeholder="Bienvenida al mundo, Julia…"
            />
          </UFormGroup>
        </form>
        <template #footer>
          <div class="flex justify-end gap-2">
            <UButton variant="ghost" color="gray" @click="editando = null">
              Cancelar
            </UButton>
            <UButton @click="guardar">
              Guardar
            </UButton>
          </div>
        </template>
      </UCard>
    </UModal>

    <FotoModal
      v-if="ampliada"
      :url="ampliada"
      alt="Tarjeta escrita a mano"
      @close="ampliada = null"
    />

    <ConfirmModal
      v-if="aBorrar !== null"
      titulo="Eliminar tarjeta"
      descripcion="Se borra la foto y lo que hayas anotado. No se puede deshacer."
      confirm-label="Eliminar"
      @close="aBorrar = null"
      @confirm="borrar"
    />
  </div>
</template>

import { defineStore } from 'pinia'

/** Una tarjeta escrita a mano, fotografiada.
 *
 * No es una FotoRegalo: aquellas son fotos de Julia usando lo que le
 * regalaron. Acá lo que se guarda es lo que alguien escribió, y no
 * siempre viene con un regalo.
 */
export interface Tarjeta {
  id: number
  /** Quién la escribió. Vacío es válido: hay tarjetas sin firmar. */
  persona: string
  /** Transcripción, para poder buscarla y para cuando la letra cueste. */
  mensaje: string | null
  imagen_url: string | null
  fecha: string
  created_at: string
}

export const useTarjetasStore = defineStore('tarjetas', {
  state: () => ({
    tarjetas: [] as Tarjeta[],
    personas: [] as string[],
    cargando: false,
  }),
  actions: {
    _reemplazar(tarjeta: Tarjeta) {
      const idx = this.tarjetas.findIndex((t) => t.id === tarjeta.id)
      if (idx >= 0) this.tarjetas[idx] = tarjeta
    },
    async fetchAll(persona?: string) {
      const api = useApi()
      this.cargando = true
      try {
        this.tarjetas = await api<Tarjeta[]>('/tarjetas', {
          query: persona ? { persona } : undefined,
        })
      } finally {
        this.cargando = false
      }
    },
    async fetchPersonas() {
      const api = useApi()
      this.personas = await api<string[]>('/tarjetas/personas')
      return this.personas
    },
    async crear(datos: { persona?: string; mensaje?: string } = {}) {
      const api = useApi()
      const tarjeta = await api<Tarjeta>('/tarjetas', {
        method: 'POST',
        body: datos,
      })
      this.tarjetas.unshift(tarjeta)
      return tarjeta
    },
    async editar(
      id: number,
      body: { persona?: string; mensaje?: string | null; fecha?: string },
    ) {
      const api = useApi()
      const tarjeta = await api<Tarjeta>(`/tarjetas/${id}`, {
        method: 'PATCH',
        body,
      })
      this._reemplazar(tarjeta)
      return tarjeta
    },
    async eliminar(id: number) {
      const api = useApi()
      await api(`/tarjetas/${id}`, { method: 'DELETE' })
      this.tarjetas = this.tarjetas.filter((t) => t.id !== id)
    },
    /** Crea la tarjeta y le sube la foto de una.
     *
     * La tarjeta nace al elegir la imagen porque el presign necesita su
     * id: la key lleva el dueño adentro y así el backend puede validar
     * que la foto confirmada es de esta tarjeta y no de otra.
     */
    async subir(file: File) {
      const api = useApi()
      const tarjeta = await this.crear()
      try {
        const presign = await api<{ upload_url: string; key: string }>(
          `/tarjetas/${tarjeta.id}/imagen/presign`,
          {
            method: 'POST',
            body: { content_type: file.type, size_bytes: file.size },
          },
        )
        await $fetch(presign.upload_url, {
          method: 'PUT',
          body: file,
          headers: { 'Content-Type': file.type },
        })
        const conFoto = await api<Tarjeta>(`/tarjetas/${tarjeta.id}/imagen`, {
          method: 'POST',
          body: { key: presign.key },
        })
        this._reemplazar(conFoto)
        return conFoto
      } catch (e) {
        // Sin foto la tarjeta no es nada, y dejarla suelta ensucia la
        // galería con huecos que nadie sabe de dónde salieron.
        await this.eliminar(tarjeta.id).catch(() => {})
        throw e
      }
    },
  },
})

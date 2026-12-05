import { mockNuxtImport } from '@nuxt/test-utils/runtime'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { Tarjeta } from '~/stores/tarjetas'
import { useTarjetasStore } from '~/stores/tarjetas'

const { apiMock, fetchMock } = vi.hoisted(() => ({
  apiMock: vi.fn(),
  fetchMock: vi.fn(),
}))
mockNuxtImport('useApi', () => () => apiMock)
vi.stubGlobal('$fetch', fetchMock)

function tarjeta(over: Partial<Tarjeta> = {}): Tarjeta {
  return {
    id: 1,
    persona: 'Tía Ana',
    mensaje: null,
    imagen_url: null,
    fecha: '2026-11-15',
    created_at: '2026-11-15T12:00:00Z',
    ...over,
  }
}

describe('store tarjetas', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    apiMock.mockReset()
    fetchMock.mockReset()
  })

  it('fetchAll trae la galería', async () => {
    const store = useTarjetasStore()
    apiMock.mockResolvedValue([tarjeta(), tarjeta({ id: 2 })])

    await store.fetchAll()

    expect(apiMock).toHaveBeenCalledWith('/tarjetas', { query: undefined })
    expect(store.tarjetas).toHaveLength(2)
    expect(store.cargando).toBe(false)
  })

  it('cargando vuelve a false aunque falle', async () => {
    const store = useTarjetasStore()
    apiMock.mockRejectedValue(new Error('sin red'))

    await expect(store.fetchAll()).rejects.toThrow()
    expect(store.cargando).toBe(false)
  })

  it('fetchAll filtra por persona', async () => {
    const store = useTarjetasStore()
    apiMock.mockResolvedValue([])

    await store.fetchAll('Ana')

    expect(apiMock).toHaveBeenCalledWith('/tarjetas', {
      query: { persona: 'Ana' },
    })
  })

  it('subir crea la tarjeta, la sube a R2 y confirma', async () => {
    const store = useTarjetasStore()
    const file = new File(['x'], 'tarjeta.webp', { type: 'image/webp' })
    apiMock
      .mockResolvedValueOnce(tarjeta({ id: 7, persona: '' }))
      .mockResolvedValueOnce({ upload_url: 'https://r2/put', key: 'tarjetas/7/a.webp' })
      .mockResolvedValueOnce(tarjeta({ id: 7, imagen_url: 'https://cdn/7.webp' }))
    fetchMock.mockResolvedValue(undefined)

    const creada = await store.subir(file)

    expect(apiMock).toHaveBeenNthCalledWith(2, '/tarjetas/7/imagen/presign', {
      method: 'POST',
      body: { content_type: 'image/webp', size_bytes: file.size },
    })
    expect(fetchMock).toHaveBeenCalledWith('https://r2/put', {
      method: 'PUT',
      body: file,
      headers: { 'Content-Type': 'image/webp' },
    })
    expect(creada.imagen_url).toBe('https://cdn/7.webp')
    expect(store.tarjetas[0]!.imagen_url).toBe('https://cdn/7.webp')
  })

  it('si la subida falla, no deja la tarjeta vacía en la galería', async () => {
    // Sin foto la tarjeta no es nada, y quedaría como un hueco que nadie
    // sabe de dónde salió.
    const store = useTarjetasStore()
    const file = new File(['x'], 'tarjeta.webp', { type: 'image/webp' })
    apiMock
      .mockResolvedValueOnce(tarjeta({ id: 7 }))
      .mockRejectedValueOnce(new Error('R2 caído'))
      .mockResolvedValueOnce(undefined)

    await expect(store.subir(file)).rejects.toThrow()

    expect(apiMock).toHaveBeenNthCalledWith(3, '/tarjetas/7', { method: 'DELETE' })
    expect(store.tarjetas).toHaveLength(0)
  })

  it('editar reemplaza la tarjeta en la galería', async () => {
    const store = useTarjetasStore()
    store.tarjetas = [tarjeta({ id: 1, persona: '' })]
    apiMock.mockResolvedValue(tarjeta({ id: 1, persona: 'Prima Sofía' }))

    await store.editar(1, { persona: 'Prima Sofía' })

    expect(store.tarjetas[0]!.persona).toBe('Prima Sofía')
  })

  it('eliminar la saca de la galería', async () => {
    const store = useTarjetasStore()
    store.tarjetas = [tarjeta({ id: 1 }), tarjeta({ id: 2 })]
    apiMock.mockResolvedValue(undefined)

    await store.eliminar(1)

    expect(store.tarjetas.map((t) => t.id)).toEqual([2])
  })
})

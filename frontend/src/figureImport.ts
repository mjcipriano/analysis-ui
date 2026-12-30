/** Adding image files to a figure layout (the "Add image" button and files dropped on the figure). */
import { useSyncExternalStore } from 'react'
import { api } from './api'
import { depthOf, layoutPanels, newImagePanel, panelsPatch, replaceImage } from './figure'
import { commitElements, elementsOf } from './elements'
import { uid } from './format'
import { useStore } from './store'

const IMAGE_FILE = /\.(png|jpe?g|tiff?|gif|webp|bmp|svgz?|pdf)$/i

export function isImageFile(f: File): boolean {
  return IMAGE_FILE.test(f.name) || (f.type.startsWith('image/') && !/\.(csv|tsv|txt|xlsx?)$/i.test(f.name))
}

let busy = 0
const listeners = new Set<() => void>()
const bump = (d: number) => { busy += d; listeners.forEach((f) => f()) }

/** Number of image files being prepared right now. */
export function useImagesImporting(): number {
  return useSyncExternalStore((f) => { listeners.add(f); return () => listeners.delete(f) }, () => busy)
}

/** Send each file to the server for normalising and append it as an image panel. Returns the ids of the new panels. */
export async function addImagesToLayout(layoutId: string, files: File[]): Promise<string[]> {
  const { toast, patchLayout } = useStore.getState()
  const added: string[] = []
  for (const file of files) {
    bump(1)
    try {
      const res = await api.importImage(file)
      if (res.status !== 'ok') { toast(res.message, 'error'); continue }
      const layout = useStore.getState().layouts.find((l) => l.id === layoutId)      // the latest: imports are asynchronous
      if (!layout) break
      if (layout.canvas) {               // a schematic has no panels: the image becomes a free element in the middle of the canvas
        const img = res.image, pageH = layout.canvas.height / layout.width, n = elementsOf(layoutId).length % 8
        const w = Math.min(0.3, pageH * 0.6 * img.width / img.height), id = uid('el')
        commitElements(layoutId, [...elementsOf(layoutId), { id, kind: 'image', name: String(img.name || 'Image'), src: img.src, ...(img.preview ? { preview: img.preview } : {}), px: img.width, py: img.height, ...depthOf(img), ...(img.levels ? { adjust: { black: img.levels.black, white: img.levels.white } } : {}),
          x: Math.round((0.5 - w / 2 + n * 0.02) * 1e5) / 1e5, y: Math.round((Math.max(0, pageH / 2 - w * img.height / img.width / 2) + n * 0.02) * 1e5) / 1e5, w: Math.round(w * 1e5) / 1e5 }])
        added.push(id)
        continue
      }
      const panel = newImagePanel(res.image)
      patchLayout(layoutId, panelsPatch([...layoutPanels(layout), panel]))
      added.push(panel.id)
      if (res.image.pages > 1) toast(`“${file.name}” has ${res.image.pages} ${res.image.pdf ? 'pages' : 'frames'}; the first is used. Choose another one in the image panel's settings.`)
      else if (res.image.downscaled) toast(`“${file.name}” was ${res.image.original_width} × ${res.image.original_height} px and has been reduced to ${res.image.width} × ${res.image.height} px to keep the project small.`)
      else if (res.image.calibration) toast(`“${file.name}”: calibration read from the file (${res.image.calibration.pixels_per_unit} px per ${res.image.calibration.unit}).`)
    } catch (e: any) { toast(e?.message ?? `“${file.name}” could not be added.`, 'error') }
    finally { bump(-1) }
  }
  return added
}

/** Swap the file of an image panel and keep its crop, scale bar, annotations and labels. `page` picks the page of a PDF. */
export async function replaceImageInLayout(layoutId: string, panelId: string, file: File, page = 1): Promise<boolean> {
  const { toast, patchLayout } = useStore.getState()
  bump(1)
  try {
    const res = await api.importImage(file, page)
    if (res.status !== 'ok') { toast(res.message, 'error'); return false }
    const layout = useStore.getState().layouts.find((l) => l.id === layoutId)
    const old = layout && layoutPanels(layout).find((p) => p.id === panelId)
    if (!layout || !old || old.kind !== 'image') return false
    const { panel, notes } = replaceImage(old, res.image)
    patchLayout(layoutId, panelsPatch(layoutPanels(layout).map((p) => (p.id === panelId ? panel : p))))
    toast([`Image replaced with “${file.name}”; crop, scale bar, annotations and labels were kept.`, ...notes].join(' '))
    return true
  } catch (e: any) { toast(e?.message ?? `“${file.name}” could not be read.`, 'error'); return false }
  finally { bump(-1) }
}

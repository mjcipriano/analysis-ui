import { useLayoutEffect, useRef } from 'react'
import { sanitizeSvg } from '../edit/sanitize'
import { svgUrl } from '../format'

const CSS = ':host{display:block;width:100%;height:100%} svg{display:block;width:100%;height:100%}'

/**
 * A graph drawn by matplotlib or ggplot2: the picture you see is the SVG as an image (exactly what is
 * exported), and under it lies an invisible, cleaned copy of the same SVG as page content, so that its parts
 * can be located. The copy lives in a shadow root: the ids and style rules of the drawing stay inside it.
 */
export function InlineSvg({ svg, label, onDrawn }: { svg: string; label: string; onDrawn: (el: SVGSVGElement | null) => void }) {
  const host = useRef<HTMLDivElement>(null)
  const cb = useRef(onDrawn)
  cb.current = onDrawn

  useLayoutEffect(() => {
    const el = host.current
    if (!el) return
    const node = sanitizeSvg(svg)
    const root = el.shadowRoot ?? el.attachShadow({ mode: 'open' })
    const style = document.createElement('style')
    style.textContent = CSS
    if (node) {
      node.setAttribute('width', '100%')
      node.setAttribute('height', '100%')
      root.replaceChildren(style, node)
    } else root.replaceChildren()
    cb.current(node)
    return () => cb.current(null)
  }, [svg])

  return (
    <>
      <div ref={host} className="inline-svg" aria-hidden />
      <img src={svgUrl(svg)} alt={label} draggable={false} style={{ position: 'relative', width: '100%', height: '100%' }} />
    </>
  )
}

/**
 * Make a graph's SVG safe to put into the page. Names, titles and labels typed or imported by the user end
 * up in these drawings, so only drawing elements are kept: no scripts, no foreign content, no event
 * handlers, no animation, and no reference to anything outside the drawing itself.
 */
const ELEMENTS = new Set(['svg', 'g', 'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon', 'text', 'tspan',
  'textpath', 'defs', 'clippath', 'use', 'image', 'lineargradient', 'radialgradient', 'stop', 'pattern', 'mask', 'marker',
  'symbol', 'title', 'desc', 'style', 'filter', 'fegaussianblur', 'feoffset', 'femerge', 'femergenode', 'fecolormatrix'])

/** url(...) may only point into the drawing */
const externalUrl = /url\(\s*(?!['"]?#)/i
const safeImage = /^data:image\/(png|jpe?g|gif|webp);base64,/i

function cleanCss(css: string): string {
  // escapes could spell url( or @import in disguise
  if (css.includes('\\') || /@import|expression\s*\(/i.test(css) || externalUrl.test(css)) return ''
  return css
}

function clean(el: Element) {
  for (const child of Array.from(el.children)) {
    if (!ELEMENTS.has(child.localName.toLowerCase()) || child.namespaceURI !== 'http://www.w3.org/2000/svg') child.remove()
    else clean(child)
  }
  for (const attr of Array.from(el.attributes)) {
    const name = attr.localName.toLowerCase()
    const value = attr.value
    if (name.startsWith('on')) el.removeAttributeNode(attr)
    else if (name === 'href' || name === 'src') {
      if (!(value.startsWith('#') || (el.localName === 'image' && safeImage.test(value)))) el.removeAttributeNode(attr)
    } else if (name === 'style') {
      if (!cleanCss(value)) el.removeAttributeNode(attr)
    } else if (externalUrl.test(value)) el.removeAttributeNode(attr)
  }
  if (el.localName === 'style') el.textContent = cleanCss(el.textContent ?? '')
}

/** The cleaned <svg> element (ready to be imported into the page), or null if the text is not an SVG. */
export function sanitizeSvg(svg: string): SVGSVGElement | null {
  // DOMParser builds an inert document: nothing in it runs or loads while it is being cleaned
  const doc = new DOMParser().parseFromString(svg, 'image/svg+xml')
  const root = doc.documentElement
  if (!root || root.localName !== 'svg' || doc.getElementsByTagName('parsererror').length) return null
  clean(root)
  return document.importNode(root, true) as unknown as SVGSVGElement
}

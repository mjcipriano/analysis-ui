/** Panel arrangements for multi-graph figures. */

export interface Cell { col: number; row: number; colspan: number; rowspan: number }

export const TEMPLATES: { id: string; label: string; hint: string }[] = [
  { id: 'grid', label: 'Grid', hint: 'Equal panels, left to right' },
  { id: 'row', label: 'Row', hint: 'All side by side' },
  { id: 'column', label: 'Column', hint: 'Stacked' },
  { id: '1+2', label: '1 over 2', hint: 'One wide panel on top' },
  { id: '2+1', label: '2 over 1', hint: 'One wide panel at the bottom' },
  { id: '1|2', label: '1 beside 2', hint: 'One tall panel on the left' },
  { id: '2|1', label: '2 beside 1', hint: 'One tall panel on the right' },
  { id: '1+3', label: '1 over 3', hint: 'Wide panel on top, three below' },
  { id: '3+1', label: '3 over 1', hint: 'Three on top, wide panel below' },
  { id: 'hero+grid', label: 'Hero + grid', hint: 'First panel wide, the rest in a grid' },
]

function grid(n: number, cols: number, rowOffset = 0, from = 0): Cell[] {
  return Array.from({ length: n }, (_, i) => ({ col: (i + from) % cols, row: rowOffset + Math.floor((i + from) / cols), colspan: 1, rowspan: 1 }))
}

/** Cells (in grid units) for `n` panels and the number of grid columns. */
export function layoutCells(template: string | undefined, n: number, cols: number): { cols: number; cells: Cell[] } {
  const c = Math.max(1, Math.min(cols, 8))
  if (n <= 0) return { cols: c, cells: [] }
  const wide = (k: number, row: number): Cell => ({ col: 0, row, colspan: k, rowspan: 1 })
  switch (template) {
    case 'row': return { cols: n, cells: grid(n, n) }
    case 'column': return { cols: 1, cells: grid(n, 1) }
    case '1+2': case '1+3': {
      const k = template === '1+2' ? 2 : 3
      if (n < 2) break
      return { cols: k, cells: [wide(k, 0), ...grid(n - 1, k, 1)] }
    }
    case '2+1': case '3+1': {
      const k = template === '2+1' ? 2 : 3
      if (n <= k) break
      const rows = Math.ceil((n - 1) / k)
      return { cols: k, cells: [...grid(n - 1, k), wide(k, rows)] }
    }
    case '1|2': {
      if (n < 3) break
      const rest = n - 1
      return { cols: 2, cells: [{ col: 0, row: 0, colspan: 1, rowspan: rest }, ...Array.from({ length: rest }, (_, i) => ({ col: 1, row: i, colspan: 1, rowspan: 1 }))] }
    }
    case '2|1': {
      if (n < 3) break
      const rest = n - 1
      return { cols: 2, cells: [...Array.from({ length: rest }, (_, i) => ({ col: 0, row: i, colspan: 1, rowspan: 1 })), { col: 1, row: 0, colspan: 1, rowspan: rest }] }
    }
    case 'hero+grid': {
      if (n < 2) break
      const k = Math.max(2, Math.min(c, n - 1))
      return { cols: k, cells: [wide(k, 0), ...grid(n - 1, k, 1)] }
    }
  }
  const k = Math.min(c, n)
  return { cols: k, cells: grid(n, k) }
}

export function layoutRows(cells: Cell[]): number {
  return cells.reduce((m, c) => Math.max(m, c.row + c.rowspan), 1)
}

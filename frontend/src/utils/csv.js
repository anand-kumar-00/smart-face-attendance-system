function escapeCell(value) {
  let text = String(value ?? '')
  // Stop spreadsheet apps from running user text such as "=SUM(...)" as a formula
  if (typeof value === 'string' && /^[=+\-@]/.test(text)) {
    text = `'${text}`
  }
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

export function toCsv(headers, rows) {
  return [headers, ...rows].map((row) => row.map(escapeCell).join(',')).join('\r\n')
}

export function downloadCsv(filename, csvText) {
  // The BOM makes Excel read the file as UTF-8
  const blob = new Blob(['\ufeff', csvText], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

import { copyText, type Draft } from './draft'

const deviceName = /^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])$/i
const maxStemLength = 80

function trimStem(stem: string) {
  return [...stem].slice(0, maxStemLength).join('').replace(/[. ]+$/, '')
}

export function textFilename(title: string) {
  const stem = trimStem(title.trim().replace(/[<>:"/\\|?*\p{Cc}]/gu, '_'))
  if (!stem) return 'Untitled note.txt'
  // Windows also reserves these device names when followed by an extension.
  const base = stem.split('.', 1)[0].trimEnd()
  return `${deviceName.test(base) ? trimStem(`_${stem}`) : stem}.txt`
}

export function downloadNote(draft: Draft) {
  const link = document.createElement('a')
  const blob = new Blob([copyText(draft)], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  try {
    link.href = url
    link.download = textFilename(draft.title)
    link.hidden = true
    document.body.append(link)
    link.click()
  } finally {
    link.remove()
    // Give the browser time to consume the URL after the download is triggered.
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
}

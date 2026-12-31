// Membuat PDF dan isi buku digital (JSON) dari panduan Markdown di folder ini.
// PDF: frontend/public/panduan; isi buku: frontend/src/pages/guide/content. Naikkan VERSION di
// frontend/src/pages/guide/guides.js setelah membuat ulang.
// Pakai: node buat-pdf.mjs <folder berisi node_modules/marked> <path chrome.exe> <folder sementara>
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

const here = import.meta.dirname
const [modules, chrome, temp] = process.argv.slice(2)
const { marked } = await import(pathToFileURL(path.join(modules, 'node_modules/marked/lib/marked.esm.js')))
const css = `
@page { size: A4; margin: 16mm 16mm 18mm; @bottom-center { content: counter(page) ' / ' counter(pages); font: 9pt 'Segoe UI', sans-serif; color: #64748b } }
body { font: 10.5pt/1.55 'Segoe UI', Arial, sans-serif; color: #1e293b; margin: 0 }
h1 { font-size: 24pt; color: #14532d; border-bottom: 3px solid #1f8a4c; padding-bottom: 6px; margin: 0 0 10px }
h2 { font-size: 15pt; color: #14532d; margin: 22px 0 6px } h3 { font-size: 12pt; margin: 14px 0 4px }
h2, h3 { break-after: avoid } p, ul, ol { margin: 6px 0 } li { margin: 3px 0 }
.gambar { break-inside: avoid; text-align: center; margin: 12px 0 }
.gambar img { width: 74%; border: 1px solid #cbd5e1; border-radius: 6px } .gambar span { display: block; font-size: 9pt; color: #64748b }
blockquote { margin: 10px 0; padding: 6px 12px; background: #fffbeb; border-left: 4px solid #f59e0b; break-inside: avoid }
table { break-inside: avoid; border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt } tr { break-inside: avoid }
th, td { border: 1px solid #cbd5e1; padding: 5px 8px; text-align: left; vertical-align: top } th { background: #ecfdf3 }
code { font-family: Consolas, monospace; background: #f1f5f9; padding: 0 4px; border-radius: 3px }
li:has(> input) { list-style: none; margin-left: -18px }`

const output = path.join(here, '../../frontend/public/panduan') // dibuka dari menu Panduan di aplikasi
const content = path.join(here, '../../frontend/src/pages/guide/content')

// Satu bab = satu judul `##`. Ukuran gambar ditulis agar tata letak halaman tidak bergeser saat gambar dimuat.
function writeBook(name, text) {
  const [head, ...sections] = text.split(/^## /m)
  const intro = head.replace(/^# .+/m, '').replace(/^.*menu \*\*Panduan\*\*.*$/m, '').trim()
  const parse = (markdown) =>
    marked.parse(markdown, { gfm: true }).replace(/<p><img src="[^"]*\/gambar\/([^"]+)" alt="([^"]*)"><\/p>/g, (_, file, alt) =>
      `<figure><img src="/panduan/gambar/${file}" alt="${alt}" width="1770" height="1140"><figcaption>${alt}</figcaption></figure>`)
  const chapters = sections.map((section) => {
    const [title, ...lines] = section.split('\n')
    const [, number, label] = title.trim().match(/^(\d+)\. (.+)$/)
    return { number: Number(number), title: label, html: parse(lines.join('\n')).trim() }
  })
  const book = { title: text.match(/^# (.+)/m)[1], intro: parse(intro).trim(), chapters }
  fs.mkdirSync(content, { recursive: true })
  fs.writeFileSync(path.join(content, `${name.toLowerCase()}.json`), `${JSON.stringify(book, null, 2)}\n`)
}

for (const name of ['PANDUAN-SUPER-ADMIN', 'PANDUAN-ADMIN-SEKOLAH', 'PANDUAN-GURU', 'PANDUAN-SISWA']) {
  const text = fs.readFileSync(path.join(here, `${name}.md`), 'utf8')
  writeBook(name, text)
  const body = marked
    .parse(text, { gfm: true, breaks: false })
    .replace(/<p><img src="([^"]+)" alt="([^"]*)"><\/p>/g, (_, src, alt) => {
      const url = pathToFileURL(path.join(here, src)).href
      return `<div class="gambar"><img src="${url}"><span>${alt}</span></div>`
    })
  const html = path.join(temp, `${name}.html`)
  const title = text.match(/^# (.+)/m)[1]
  fs.writeFileSync(html, `<!doctype html><html lang="id"><meta charset="utf-8"><title>${title}</title><style>${css}</style>${body}</html>`)
  execFileSync(chrome, ['--headless=new', '--allow-file-access-from-files', '--no-pdf-header-footer', `--user-data-dir=${path.join(temp, 'chrome-pdf')}`, `--print-to-pdf=${path.join(output, `${name.toLowerCase()}.pdf`)}`, pathToFileURL(html).href], { stdio: 'ignore' })
  console.log('ok', name)
}

import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import '@fontsource/huninn/chinese-traditional-400.css'
import '@fontsource/huninn/latin-400.css'
import '@fontsource/noto-sans-tc/400.css'
import '@fontsource/noto-sans-tc/500.css'
import '@fontsource/noto-sans-tc/700.css'
import './style.css'

// Meme images are not part of the public release. If one fails to load, show a labelled placeholder
// instead of a broken image (covers every page, including the graph-analysis demo).
const MISSING = 'data:image/svg+xml,' + encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="180" viewBox="0 0 240 180">' +
  '<rect width="240" height="180" rx="12" fill="#e9ecf2"/>' +
  '<text x="120" y="86" text-anchor="middle" font-family="sans-serif" font-size="17" fill="#5b6475">圖片未公開</text>' +
  '<text x="120" y="110" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#5b6475">Image not included</text></svg>')
document.addEventListener('error', e => {
  const img = e.target
  if (img instanceof HTMLImageElement && img.src.includes('/images/') && img.src !== MISSING) {
    img.src = MISSING
    img.title = img.alt
  }
}, true)

createRoot(document.getElementById('root')).render(<App />)

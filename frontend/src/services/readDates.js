import { batchNumber } from './batchNumber'
import { createWorker } from 'tesseract.js'
import workerPath from 'tesseract.js/dist/worker.min.js?url'
import corePath from 'tesseract.js-core/tesseract-core-lstm.wasm.js?url'
import language from '@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz?url'
import { labelDates, possibleDates } from './labelDates'

async function prepare(file, area) {
  const bitmap = await createImageBitmap(file)
  const {x, y, width, height} = area || {x:0, y:0, width:1, height:1}
  const w = width * bitmap.width
  const h = height * bitmap.height
  const scale = Math.min(4, 2400 / Math.max(w, h))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(w * scale))
  canvas.height = Math.max(1, Math.round(h * scale))
  const context = canvas.getContext('2d')
  context.drawImage(bitmap, x * bitmap.width, y * bitmap.height, w, h, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  return canvas
}

// Stretch the middle 98% of brightness values and invert light-on-dark print.
function enhance(canvas) {
  const ctx = canvas.getContext('2d')
  const image = ctx.getImageData(0, 0, canvas.width, canvas.height)
  const pixels = image.data
  const histogram = new Uint32Array(256)
  for (let i = 0; i < pixels.length; i += 4) {
    const value = Math.round((pixels[i] + 2 * pixels[i+1] + pixels[i+2]) / 4)
    pixels[i] = value
    histogram[value]++
  }
  function percentile(fraction) {
    let total = 0
    return histogram.findIndex(count => (total += count) >= fraction * pixels.length / 4)
  }
  const low = percentile(0.01)
  const high = percentile(0.99)
  const invert = percentile(0.5) < (low + high) / 2
  for (let i = 0; i < pixels.length; i += 4) {
    const value = (pixels[i] - low) * 255 / Math.max(1, high - low)
    pixels[i] = pixels[i+1] = pixels[i+2] = invert ? 255 - value : value
  }
  ctx.putImageData(image, 0, 0)
}

function score({readings, confidence}) {
  const clear = Object.values(readings).filter(r => (r.date && !r.warning) || r.ambiguous).length
  return (confidence >= 60 ? clear * 1000 : 0) + clear * 100 + confidence
}

export async function readDates(file, area, signal) {
  const langPath = new URL('.', new URL(language, location.href)).href
  const pending = createWorker('eng', 1, { workerPath, corePath, langPath })
  let timer, cancel
  const stopped = new Promise((_, reject) => {
    cancel = () => reject(new Error('Reading cancelled'))
    signal.addEventListener('abort', cancel)
    timer = setTimeout(cancel, 30000)
  })
  try {
    const worker = await Promise.race([pending, stopped])
    async function recognize(input) {
      const {data} = await Promise.race([worker.recognize(input), stopped])
      return { text:data.text, candidates:possibleDates(data.text), number:batchNumber(data.text), readings:labelDates(data.text), confidence:data.confidence }
    }
    const canvas = area ? await prepare(file, area) : null
    const first = await recognize(canvas || file)
    if (score(first) >= 2000) return first
    try {
      const adjusted = canvas || await prepare(file, null)
      enhance(adjusted)
      await Promise.race([worker.setParameters({tessedit_pageseg_mode: area ? '6' : '11'}), stopped])
      const second = await recognize(adjusted)
      const [best, other] = score(second) > score(first) ? [second,first] : [first,second]
      return {
        ...best,
        alternate:other.text.trim() !== best.text.trim() ? other.text.trim() : '',
        candidates:[...new Set([...best.candidates, ...other.candidates])],
      }
    } catch {
      return first
    }
  } finally {
    clearTimeout(timer)
    signal.removeEventListener('abort', cancel)
    pending.then(worker => worker.terminate()).catch(() => {})
  }
}

import { prepareZXingModule, readBarcodes } from 'zxing-wasm/reader'
import wasm from 'zxing-wasm/reader/zxing_reader.wasm?url'

prepareZXingModule({ overrides: { locateFile: () => wasm } })

export async function readBarcode(image, crop) {
  const canvas = document.createElement('canvas')
  const w = image.naturalWidth
  const h = image.naturalHeight
  const { x, y, width, height } = crop || { x:0, y:0, width:1, height:1 }
  const scale = Math.min(1, 2000 / Math.max(width*w, height*h))
  canvas.width = Math.max(1, Math.round(width*w*scale))
  canvas.height = Math.max(1, Math.round(height*h*scale))
  const ctx = canvas.getContext('2d')
  ctx.drawImage(image, Math.round(x*w), Math.round(y*h), Math.round(width*w), Math.round(height*h),
    0, 0, canvas.width, canvas.height)
  return decodePixels(ctx.getImageData(0, 0, canvas.width, canvas.height))
}

export async function decodePixels(image) {
  const { width, height, data } = image
  const options = { tryRotate:true, tryHarder:true }
  const hits = await readBarcodes(image, options)
  if (hits.length) return [...new Set(hits.map(hit => hit.text))]
  if (Math.max(width,height) > 1000) return []

  // Sharpen across the bars and interpolate small labels along their long axis.
  const tall = height > width
  const stride = tall ? width*4 : 4
  const outWidth = tall ? width : width*3
  const outHeight = tall ? height*3 : height
  const pixels = new Uint8ClampedArray(outWidth*outHeight*4)
  for (const [radius, gain] of [[1,1],[2,0.5],[3,1.5],[3,2]]) {
    const sharpened = data.slice()
    const offset = radius*stride
    for (let i=offset; i<data.length-offset; i++) {
      sharpened[i] += gain*(data[i] - (data[i-offset]+data[i+offset])/2)
    }
    for (let y=0; y<height; y++) {
      for (let x=0; x<width; x++) {
        const source = (y*width+x)*4
        const dest = tall ? (y*3*width+x)*4 : source*3
        const next = (tall ? y+1<height : x+1<width) ? source+stride : source
        for (let c=0; c<4; c++) {
          const a = sharpened[source+c], b = sharpened[next+c]
          pixels[dest+c] = a
          pixels[dest+stride+c] = (2*a+b)/3
          pixels[dest+2*stride+c] = (a+2*b)/3
        }
      }
    }
    const results = await readBarcodes({data:pixels,width:outWidth,height:outHeight}, {...options,minLineCount:1})
    if (results.length) return [...new Set(results.map(hit => hit.text))]
  }
  return []
}

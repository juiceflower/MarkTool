export function containedImageBox(component) {
  const container = component?.$el
  const image = container?.querySelector('img')
  if (!image?.naturalWidth || !image.clientWidth || !image.clientHeight) return null

  const rect = image.getBoundingClientRect()
  const frame = container.getBoundingClientRect()
  const scale = Math.min(rect.width / image.naturalWidth, rect.height / image.naturalHeight)
  const width = image.naturalWidth * scale
  const height = image.naturalHeight * scale
  return {
    width,
    height,
    left: rect.left + (rect.width - width) / 2,
    top: rect.top + (rect.height - height) / 2,
    frame,
  }
}

export function displayedPoint(point, component, image) {
  if (point.space !== 'IMAGE') return point
  const box = containedImageBox(component)
  if (!box || !image.width || !image.height) return null
  return {
    ...point,
    x: box.left - box.frame.left + point.x * box.width / image.width,
    y: box.top - box.frame.top + point.y * box.height / image.height,
  }
}

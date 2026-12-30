// All points use the original image coordinates, independent of display zoom.
// Height is measured on the same pole, from bare ground to a fixed visible mark.
const SnowRuler = (() => {
  const DISTURBANCE = 2  // Hypothetical radial error (pixels) for each manual pick.
  const length = (a, b) => Math.hypot(b.x - a.x, b.y - a.y)

  function segment(photo) {
    if (!photo || !Number.isInteger(photo.width) || !Number.isInteger(photo.height) ||
        photo.width < 1 || photo.height < 1) return null
    const {top, base} = photo
    for (const p of [top, base]) {
      if (!p || !Number.isFinite(p.x) || !Number.isFinite(p.y) ||
          p.x < 0 || p.y < 0 || p.x > photo.width || p.y > photo.height) return null
    }
    return {px: length(top, base), vertical: base.y > top.y,
            angle: Math.atan2(base.x - top.x, base.y - top.y)}
  }

  function measure(bare, snow, heightCm) {
    const a = segment(bare)
    const b = segment(snow)
    const empty = {depthCm: null, fraction: null}
    if (!a || !b) return {...empty, status: 'missing'}
    if (!a.vertical || !b.vertical) return {...empty, status: 'order'}
    const scale = bare.width / snow.width
    // Two uncropped versions may differ by a pixel after resampling.
    if (Math.abs(bare.height - snow.height * scale) > Math.max(1, scale)) {
      return {...empty, status: 'aspect'}
    }
    // Both endpoints may move by the specified distance in opposite directions.
    const slack = 2 * DISTURBANCE
    if (Math.min(a.px, b.px) <= slack) return {...empty, status: 'tooShort'}
    const maxTilt = Math.asin(slack / a.px) + Math.asin(slack / b.px)
    if (Math.abs(a.angle - b.angle) > maxTilt + 1e-10) return {...empty, status: 'tilt'}

    const exposed = b.px * scale
    if (exposed - a.px > 1e-9) return {...empty, status: 'longer'}
    const fraction = Math.max(0, 1 - exposed / a.px)
    const parts = {barePx: a.px, snowPx: b.px, scaledPx: exposed, scale, fraction}
    if (!Number.isFinite(heightCm) || heightCm <= 0) {
      return {...parts, status: 'noScale', depthCm: null}
    }
    const depthCm = heightCm * fraction
    const low = Math.max(0, 1 - scale * (b.px + slack) / (a.px - slack))
    const high = Math.min(1, 1 - scale * (b.px - slack) / (a.px + slack))
    return {...parts, status: 'ok', depthCm, lowCm: low * heightCm, highCm: high * heightCm,
            cmPerPixel: heightCm * scale / a.px, pickError: DISTURBANCE}
  }

  function predictionsCSV(station, timestamp, result) {
    if (!['001', '002'].includes(station)) throw Error('観測地点を選んでください。')
    const match = /^(\d{4}-\d{2}-\d{2})T([01]\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?$/.exec(timestamp)
    if (!match || !Number.isFinite(Date.parse(match[1] + 'T00:00:00Z')) ||
        new Date(match[1] + 'T00:00:00Z').toISOString().slice(0, 10) !== match[1]) {
      throw Error('撮影日時を日本時間で指定してください。')
    }
    if (result?.status !== 'ok' || !Number.isFinite(result.depthCm) || result.depthCm < 0) {
      throw Error('積雪深を計算できていません。')
    }
    const time = match[1] + 'T' + match[2] + ':' + match[3] + ':' + (match[4] || '00') + '+09:00'
    return 'station_id,captured_at,estimate_cm\r\n' + station + ',' + time + ',' + result.depthCm.toFixed(1) + '\r\n'
  }
  return {measure, segment, predictionsCSV, DISTURBANCE}
})()

if (typeof module !== 'undefined' && module.exports) module.exports = SnowRuler

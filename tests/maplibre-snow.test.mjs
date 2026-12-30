import test from 'node:test'
import assert from 'node:assert/strict'
import { addSnowColumns } from '../maplibre-snow.mjs'

// 架空の値を使って、スタイル式に渡す単位と倍率を検証する。
const data = {
  type: 'FeatureCollection',
  features: [44, 30].map(cm => ({
    type: 'Feature', geometry: null,
    properties: {kind: 'synthetic', snow_depth_cm: cm, snow_depth_m: cm / 100}
  }))
}

test('積雪深の単位と高さの倍率を分け、地物を更新・削除できる', () => {
  const events = []
  const map = {
    addSource(id, opts) { this.source = {id, ...opts} },
    addLayer(layer) { this.layer = layer },
    getSource(id) {
      assert.equal(id, this.source.id)
      return {setData(d) { events.push(['update', d]) }}
    },
    removeLayer(id) { events.push(['removeLayer', id]) },
    removeSource(id) { events.push(['removeSource', id]) }
  }
  const layer = addSnowColumns(map, data)
  assert.equal(map.source.type, 'geojson')
  assert.equal(map.source.data, data)
  assert.equal(map.layer.type, 'fill-extrusion')
  assert.equal(map.layer.source, map.source.id)
  const height = map.layer.paint['fill-extrusion-height']
  assert.deepEqual(height, ['*', ['get', 'snow_depth_m'], 500])
  assert.deepEqual(data.features.map(f => f.properties.snow_depth_cm), [44, 30])
  assert.deepEqual(data.features.map(f => f.properties[height[1][1]] * height[2]), [220, 150])
  layer.update('./updated.geojson')
  layer.remove()
  assert.deepEqual(events, [['update', './updated.geojson'],
    ['removeLayer', map.layer.id], ['removeSource', map.source.id]])
  addSnowColumns(map, data, 1)
  assert.equal(map.layer.paint['fill-extrusion-height'][2], 1)
})

test('0以下・非数・無限大の倍率を拒否する', () => {
  for (const scale of [0, -1, NaN, Infinity, '500']) {
    assert.throws(() => addSnowColumns({}, data, scale), /倍率/)
  }
})

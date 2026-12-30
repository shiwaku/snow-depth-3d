// MapLibre GL JS の load 後に実行。columns.geojson は円柱の底面を表す。
export function addSnowColumns(map, data, verticalScale = 500) {
  if (!Number.isFinite(verticalScale) || verticalScale <= 0) {
    throw new Error('高さの倍率は正の数で指定してください')
  }
  const source = 'tobetsu-snow'
  const attribution = '当別町気象観測システム / 施設位置 © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> via Mapcarta'
  map.addSource(source, {type: 'geojson', data, attribution})
  map.addLayer({
    id: 'tobetsu-depth',
    type: 'fill-extrusion',
    source,
    paint: {
      'fill-extrusion-height': ['*', ['get', 'snow_depth_m'], verticalScale],
      'fill-extrusion-base': 0,
      'fill-extrusion-color': ['interpolate', ['linear'], ['get', 'snow_depth_cm'],
                               0, '#d6edff', 50, '#1682bd', 100, '#203d87'],
      'fill-extrusion-opacity': 0.9
    }
  })
  return {
    update: (newData) => map.getSource(source).setData(newData),
    remove: () => { map.removeLayer('tobetsu-depth'); map.removeSource(source) }
  }
}

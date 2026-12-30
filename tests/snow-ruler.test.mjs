import { test } from 'node:test'
import assert from 'node:assert/strict'
import tool from '../ruler/measure.js'

const {measure, predictionsCSV} = tool
const near = (got, expected) => assert.ok(Math.abs(got - expected) < 1e-6, got + ' != ' + expected)
const pole = (l, x = 120, y = 50, w = 500, h = 400) =>
  ({width: w, height: h, top: {x, y}, base: {x, y: y+l}})

test('同じ柱の長さの差と各点2 pxの影響', () => {
  const result = measure(pole(200), pole(120, 128, 60), 100)
  near(result.depthCm, 40)
  near(result.cmPerPixel, 0.5)
  near(result.lowCm, 100*(1-124/196))
  near(result.highCm, 100*(1-116/204))
  near(measure(pole(200),pole(200),100).depthCm,0)
})

test('Snow Observations Cookbook に掲載された赤いポールの例', () => {
  // https://projectpythia.org/snow-observations-cookbook/notebooks/timelapse-camera-tutorial/
  const r = measure(pole(136),pole(72),304.8)
  near(r.depthCm, 143.43529411764706)
  assert.ok(Math.abs(r.depthCm - 143.36) < 0.1) // 教材は先に cm/px を丸めている。
})

test('同一画角での解像度変更と傾いた柱', () => {
  near(measure(pole(200),pole(240, 280, 55, 1000, 800),100).depthCm,40)
  const a=pole(160), b=pole(96)
  a.base.x+=120
  b.base.x+=72
  near(measure(a,b,100).depthCm,40)
})

test('尺度が未確定なら割合だけを計算する', () => {
  for(const height of [0,-1,null,NaN,Infinity,undefined]){
    const r=measure(pole(200),pole(120),height)
    near(r.fraction,0.4)
    assert.equal(r.depthCm,null)
  }
})

test('不整合を0 cmに置き換えない', () => {
  for(const [input,status] of [[null,'missing'],[pole(201),'longer'],[pole(-5),'order'],
      [pole(3),'tooShort'],[pole(100,100,20,500,380),'aspect'],
      [{...pole(100),base:{x:185,y:150}},'tilt'],[pole(100,-1),'missing']]){
    const r=measure(pole(200),input,100)
    assert.equal(r.status,status)
    assert.equal(r.depthCm,null)
    assert.throws(()=>predictionsCSV('001','2026-12-30T09:00',r))
  }
})

test('採点用CSVで地点IDと秒を保持し、不足した日時を拒否する', () => {
  const r=measure(pole(200),pole(120),100)
  assert.equal(predictionsCSV('001','2026-12-30T09:00:37',r),
    'station_id,captured_at,estimate_cm\r\n001,2026-12-30T09:00:37+09:00,40.0\r\n')
  assert.match(predictionsCSV('002','2026-12-30T09:00',r),/09:00:00\+09:00/)
  for(const t of ['','2026-02-29T03:00','2026-01-01T25:00']) {
    assert.throws(()=>predictionsCSV('001',t,r))
  }
  assert.throws(()=>predictionsCSV('003','2026-12-30T09:00',r))
})

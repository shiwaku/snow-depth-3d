'use strict'
const el = id => document.getElementById(id)
const fmt = n => (+n.toFixed(1)).toString()
const blank = () => ({width:540, height:320, top:null, base:null, focus:'top', image:null})
const training = [262,182].map(y=>({...blank(), top:{x:270,y:62},base:{x:270,y},focus:'base'}))
const real = [blank(),blank()]
let demo=true, photos=training, result, savedHeight='', practiceHeight='100'
const panels=[]
const errors={
  missing:'写真ごとに、上の目印と柱の下端を指定してください。',
  order:'目印は地面・雪面より上に指定してください。',
  aspect:'写真の縦横比が違います。同じ範囲を撮影した、切り抜きのない写真を使ってください。',
  tooShort:'柱が短すぎるため、雪面と目印を区別できません。',
  tilt:'柱の傾きに差があります。画角と目印の位置を確認してください。',
  longer:'積雪時の柱の方が長く見えます。倍率や目印を確認してください。'
}
function scene(snow) {
  const c=document.createElement('canvas')
  c.width=540;c.height=320
  const g=c.getContext('2d')
  function rect(x,y,w,h,col){g.fillStyle=col;g.fillRect(x,y,w,h)}
  function shape(col,...points){g.beginPath();points.forEach(([x,y])=>g.lineTo(x,y));g.closePath();g.fillStyle=col;g.fill()}
  const sky=g.createLinearGradient(0,0,0,225)
  sky.addColorStop(0,'#b4d7e5');sky.addColorStop(1,'#f6fcfc')
  rect(0,0,540,320,sky)
  shape('#93b6c3',[0,137],[74,92],[168,134],[282,95],[319,116],[438,64],[540,128],[540,232],[0,232])
  shape('#e3eff3',[375,92],[438,64],[489,96],[447,82],[433,93],[420,82])
  shape('#739ca7',[0,129],[74,152],[185,118],[320,168],[475,116],[540,140],[540,234],[0,230])
  for(let k=0;k<28;k++){
    const x=k*21, h=46+38*Math.abs(Math.sin(k*12.2))
    for(let j=0;j<3;j++){
      const y=204-h+j*h*.21,w=h*(.17+.035*j)
      shape(k%2?'#486f73':'#537d7e',[x-w,y+h*.47],[x,y],[x+w,y+h*.47])
      if(snow)shape('#cbdee4',[x-w*.66,y+h*.32],[x,y],[x+w*.66,y+h*.32],[x,y+h*.23])
    }
  }
  rect(0,201,540,119,snow?'#c8dce4':'#b5bd87')
  shape(snow?'#dae8ec':'#9daa74',[0,214],[320,220],[540,201],[540,320],[0,320])
  shape(snow?'#c2d7dd':'#859567',[172,294],[262,257],[283,262],[225,295])
  rect(255,43,30,219,'#fdf8ed')
  rect(280,43,7,219,'#c5c3ae')
  rect(252,41,38,7,'#31485a')
  rect(255,55,32,7,'#125986')
  for(let y=62;y<261;y+=20){
    rect(255,y,7,10,'#cc6541')
    rect(262,y,12,1,'#4f6060')
    rect(262,y+10,6,1,'#4f6060')
  }
  if(snow){
    shape('#f6fbfd',[0,174],[115,179],[209,181],[320,183],[459,172],[540,180],[540,320],[0,320])
    shape('#e1eff5',[0,228],[138,245],[410,225],[540,229],[540,320],[0,320])
    shape('#c3d8df',[214,202],[255,182],[286,182],[251,202])
    shape('#eff7fa',[0,282],[219,298],[540,257],[540,320],[0,320])
  } else {
    for(let k=0;k<45;k++){
      const x=(k*145)%540,y=226+((k*51)%91)
      if(Math.abs(x-270)>32)shape('#72885a',[x,y],[x+4,y-8],[x+3,y])
    }
  }
  return c
}
const scenery=[scene(false),scene(true)]
function draw(i){
  const p=photos[i], c=panels[i].canvas
  const w=c.width,h=c.height,g=c.getContext('2d')
  g.clearRect(0,0,w,h)
  const source=demo?scenery[i]:p.image
  if(!source){
    g.font='500 30px system-ui';g.fillStyle='#496476';g.textAlign='center'
    g.fillText(i?'積雪時の写真を選択':'無雪時の写真を選択',w/2,h/2)
    return
  }
  const scale=Math.min(w/p.width,h/p.height),x0=(w-scale*p.width)/2,y0=(h-scale*p.height)/2
  p.transform={scale,x0,y0}
  g.drawImage(source,x0,y0,p.width*scale,p.height*scale)
  const pos=t=>[x0+t.x*scale,y0+t.y*scale]
  const r=w/c.clientWidth || 2
  if(p.top&&p.base){
    g.beginPath();g.moveTo(...pos(p.top));g.lineTo(...pos(p.base))
    g.lineWidth=4*r;g.strokeStyle='#ffffff';g.stroke()
    g.lineWidth=2*r;g.strokeStyle='#123e5b';g.stroke()
  }
  for(const k of ['top','base']){
    if(!p[k])continue
    const [x,y]=pos(p[k]),color=k==='top'?'#005ba0':'#b83f10'
    if(p.focus===k){g.beginPath();g.arc(x,y,11*r,0,Math.PI*2);g.strokeStyle=color;g.lineWidth=1.5*r;g.stroke()}
    g.beginPath();g.arc(x,y,6*r,0,Math.PI*2);g.fillStyle=color;g.fill()
    g.lineWidth=2*r;g.strokeStyle='white';g.stroke()
    if(demo){
      const label=k==='top'?'目印':i?'雪面':'地面'
      const left=x<w-90*r?x+17*r:x-66*r
      const yy=Math.max(14*r,Math.min(h-14*r,y))
      g.fillStyle=color;g.beginPath();g.roundRect(left,yy-12*r,49*r,24*r,5*r);g.fill()
      g.font='600 '+13*r+'px system-ui';g.textAlign='center';g.textBaseline='middle';g.fillStyle='white'
      g.fillText(label,left+24.5*r,yy)
    }
  }
  if(!demo && p[p.focus] && document.activeElement===c){
    const target=p[p.focus], side=Math.min(105*r,h*.46)
    const x=pos(target)[0] < w/2 ? w-side-9*r : 9*r, y=9*r
    const cx=x+side/2,cy=y+side/2
    const zoom=Math.max(3*r,scale*3)
    g.save()
    g.beginPath();g.rect(x,y,side,side);g.clip()
    g.fillStyle='#d7e1e5';g.fillRect(x,y,side,side)
    g.imageSmoothingEnabled=false
    g.drawImage(source,cx-target.x*zoom,cy-target.y*zoom,p.width*zoom,p.height*zoom)
    g.strokeStyle='#fff';g.lineWidth=4*r;g.strokeRect(x,y,side,side)
    g.beginPath()
    for(const dir of [-1,1]){
      g.moveTo(cx+4*r*dir,cy);g.lineTo(cx+17*r*dir,cy)
      g.moveTo(cx,cy+4*r*dir);g.lineTo(cx,cy+17*r*dir)
    }
    g.strokeStyle='white';g.lineWidth=3*r;g.stroke()
    g.strokeStyle='#8d2607';g.lineWidth=1.3*r;g.stroke()
    g.restore()
  }
}
function render(){
  const bare=photos[0],snow=photos[1]
  const H=el('height').valueAsNumber
  result=SnowRuler.measure(bare,snow,H)
  panels.forEach(({output,top,base},i)=>{
    const p=photos[i], s=SnowRuler.segment(p)
    output.textContent=s?fmt(s.px)+' px':'— px'
    top.setAttribute('aria-pressed',p.focus==='top')
    base.setAttribute('aria-pressed',p.focus==='base')
    draw(i)
  })
  const r=result
  el('label').textContent= r.status==='noScale'?'隠れた割合':demo?'練習例の積雪深':'積雪深の目安'
  el('depth').textContent='—'
  el('formula').textContent=errors[r.status]||''
  el('bounds').textContent=''
  if(r.status==='ok'||r.status==='noScale'){
    const percent=fmt(r.fraction*100)+'%'
    const ratio=fmt(r.barePx)+' px のうち '+fmt(r.barePx-r.scaledPx)+' px が雪の下'
    if(r.status==='noScale'){
      el('depth').textContent=percent
      el('formula').textContent=ratio
      el('bounds').textContent='実寸が分かると cm に換算できます。'
    }else{
      el('depth').textContent=fmt(r.depthCm)+' cm'
      el('formula').textContent=ratio+'。'+fmt(H)+' cm の '+percent+'。'
      el('bounds').textContent='各点が最大2 pxずれる場合の計算幅　'+fmt(r.lowCm)+'〜'+fmt(r.highCm)+' cm'
    }
    if(Math.abs(r.scale-1)>1e-9)el('formula').textContent+=' 無雪時の画像幅に換算。'
  }
  el('save').disabled=demo||r.status!=='ok'||!el('at').value
}
function showMode(isDemo){
  if(demo!==isDemo){
    if(demo)practiceHeight=el('height').value
    else savedHeight=el('height').value
    el('height').value=isDemo?practiceHeight:savedHeight
  }
  demo=isDemo
  photos=demo?training:real
  el('mode').textContent=demo?'練習用の図':'写真で測定'
  el('switch').textContent=demo?'写真で測る':'練習に戻る'
  el('export').hidden=demo
  el('help').textContent=demo?'青い点は目印、橙色の点は地面・雪面です。':'各写真で同じ目印を先に、次に柱の根元を指定します。'
  el('issue').textContent=''
  render()
}

for(const i of [0,1]){
  const title=i?'積雪時':'無雪時'
  const panel=document.createElement('section')
  panel.className='photo'
  panel.innerHTML='<div class="row"><h2>'+title+'</h2><label class="file">写真を選ぶ<input aria-label="'+title+'の写真" type="file" accept="image/jpeg,image/png,image/webp"></label></div>'+
    '<canvas aria-label="'+title+'の柱の目印と下端" tabindex="0" width="1080" height="640"></canvas>'+
    '<div class="choices"><button data-end="top">目印</button><button data-end="base">'+(i?'雪面':'地面')+'</button><output aria-label="見えている長さ"></output></div>'
  el('photos').appendChild(panel)
  const canvas=panel.querySelector('canvas')
  const [top,base]=panel.querySelectorAll('button')
  const output=panel.querySelector('output')
  panels.push({canvas,top,base,output})
  let seq=0
  panel.querySelector('input').addEventListener('change',async e=>{
    const file=e.target.files[0]
    if(!file)return
    const ticket=++seq
    const url=URL.createObjectURL(file)
    e.target.value=''
    try{
      if(!['image/png','image/jpeg','image/webp'].includes(file.type))throw Error()
      const img=new Image()
      img.src=url
      await img.decode()
      if(ticket!==seq)return
      real[i]={...blank(),image:img,width:img.naturalWidth,height:img.naturalHeight}
      if(i===0){savedHeight='';if(!demo)el('height').value=''}
      el('at').value=''
      showMode(false)
    }catch{
      el('issue').textContent='画像を開けませんでした。JPEG、PNG、WebPを選んでください。'
    }finally{URL.revokeObjectURL(url)}
  })
  for(const b of [top,base])b.onclick=()=>{
    photos[i].focus=b.dataset.end
    canvas.focus({preventScroll:true})
    render()
  }
  function locate(e){
    const p=photos[i],box=canvas.getBoundingClientRect(),t=p.transform
    if(!t)return null
    const x=((e.clientX-box.left)*canvas.width/box.width-t.x0)/t.scale
    const y=((e.clientY-box.top)*canvas.height/box.height-t.y0)/t.scale
    if(x<0||x>p.width||y<0||y>p.height)return null
    return {x,y}
  }
  canvas.onblur=()=>draw(i)
  canvas.onfocus=()=>draw(i)
  let drag=null
  canvas.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0)return
    const p=photos[i], at=locate(e)
    if(!at)return
    let selected=p.focus, best=15
    for(const k of ['top','base']){
      if(!p[k] || !p[p.focus])continue
      const dist=Math.hypot(p[k].x-at.x,p[k].y-at.y)*p.transform.scale*canvas.clientWidth/canvas.width
      if(dist<best){best=dist;selected=k}
    }
    drag={key:selected,auto:!p.top&&!p.base&&selected==='top'}
    p.focus=selected
    p[selected]=at
    canvas.setPointerCapture(e.pointerId)
    canvas.focus({preventScroll:true})
    render()
  }
  canvas.onpointermove=e=>{
    if(!drag||!e.isPrimary)return
    const at=locate(e)
    if(at){photos[i][drag.key]=at;render()}
  }
  canvas.onlostpointercapture=()=>{
    if(drag?.auto)photos[i].focus='base'
    drag=null;render()
  }
  canvas.onkeydown=e=>{
    const step={ArrowDown:[0,1],ArrowUp:[0,-1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[e.key]
    if(!step)return
    const p=photos[i], q=p[p.focus]
    if(!q)return
    e.preventDefault()
    q.x=Math.min(p.width,Math.max(0,q.x+step[0]))
    q.y=Math.min(p.height,Math.max(0,q.y+step[1]))
    render()
  }
}
el('switch').onclick=()=>showMode(!demo)
el('height').oninput=el('at').oninput=render
el('save').onclick=()=>{
  if(demo)return
  try{
    const data=SnowRuler.predictionsCSV(el('station').value,el('at').value,result)
    const link=document.createElement('a')
    link.download='predictions.csv'
    link.href=URL.createObjectURL(new Blob([data],{type:'text/csv;charset=utf-8'}))
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1000)
    el('issue').textContent=''
  }catch(err){el('issue').textContent=err.message}
}
new ResizeObserver(()=>panels.forEach((p,i)=>draw(i))).observe(el('photos'))
showMode(true)

// Borrador del piloto en /orders: se aplica solo, no pisa la revision de Tati, se puede sacar y volver a poner.
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const root = require('node:path').resolve(__dirname, '..') + '/';
let html = fs.readFileSync(root+'app/templates/orders/index.html','utf8');
html = html.slice(html.indexOf('<div class="controls" id="controls"'));
html = html.replace(/{% for w[\s\S]*?{% endfor %}/, '<button data-val="1" class="on">1</button><button data-val="2">2</button>');
html = html.replace(/<select id="supplier-select">[\s\S]*?<\/select>/,'').replace(/<div class="controls" id="puntual">[\s\S]*?{% endif %}/,'').replace(/<div class="stock-banner[\s\S]*?{% endif %}/,'');
html = html.replace(/{{ selected_mode }}/g,'weekly').replace(/{{ draft_user }}/g,'tati').replace(/{{ draft_period }}/g,'2026-12').replace(/{%[\s\S]*?%}/g,'').replace(/{{[\s\S]*?}}/g,'');
const source = fs.readFileSync(root+'app/static/js/orders.js','utf8');
const data = {items:[{supplier:'A',product:'Harina',sku:'0044',stock_real:1,stock_ideal:5,stock_real_str:'1',final_qty:4,original_qty:4},{supplier:'A',product:'Arroz',sku:'2',stock_real:0,stock_real_str:'0',final_qty:3,original_qty:3},{supplier:'C',product:'Te',sku:'5',stock_real:0,stock_real_str:'0',final_qty:2,original_qty:2}]};
const borr = (semana='1') => ({pedidos:[{id:7,proveedor:'A',semana,creado:'2026-12-14 08:10:00',stock_fecha:'2026-12-14 05:04',nota:'pedir el martes',
  items:[{sku:'0044',producto:'Harina',cantidad:7,motivo:'se vendieron 6 en 3 semanas',duda:''},
         {sku:'2',producto:'Arroz',cantidad:0,motivo:'no se vende desde octubre',duda:''},
         {sku:'9',producto:'Miel',cantidad:2,motivo:'se agoto',duda:'no esta en la planilla'}]}]});
const tick = () => new Promise(r=>setTimeout(r,0));
function page(saved={}, b=borr()) {
 const dom = new JSDOM(html,{url:'https://test/orders',runScripts:'outside-only'});
 const w=dom.window; w.alert=()=>{}; w.confirm=()=>true;
 Object.entries(saved).forEach(([k,v])=>w.localStorage.setItem(k,v));
 w.fetch=async url=>({ok:true,json:async()=>url.includes('/faltaron')?{items:[]}:url.includes('/borradores')?b:data});
 w.eval(source);
 const d=w.document;
 return {w,d,click:sel=>d.querySelector(sel).click(),qty:()=>[...d.querySelectorAll('.qin')].map(q=>q.value),
   checks:()=>[...d.querySelectorAll('.p-check')].map(c=>c.checked),bar:()=>d.querySelector('.piloto-bar')?.textContent||'',
   saved:()=>Object.fromEntries(Object.keys(w.localStorage).map(k=>[k,w.localStorage.getItem(k)]))};
}
(async()=>{
 const p=page();p.click('#btn-load');await tick();await tick();
 assert.deepEqual(p.qty(),['7','0','2'],'pone las cantidades del piloto; lo que no nombra queda igual');
 assert.deepEqual(p.checks(),[true,false,true],'cantidad 0 = desmarcado');
 assert.match(p.bar(),/preparo este pedido el 14\/12 08:10 \(stock del 14\/12 05:04\)/);
 assert.match(p.bar(),/Miel \(A\) no esta en la lista de la app: el asistente pediria 2/);
 assert.match(p.bar(),/A: pedir el martes/);
 assert.match(p.d.querySelector('.p-why').textContent,/se vendieron 6 en 3 semanas/);
 // Tati cambia algo y recarga: queda su cambio, no vuelve a poner lo del piloto
 p.click('.plus');assert.deepEqual(p.qty(),['8','0','2']);
 const r=page(p.saved());r.click('#btn-load');await tick();await tick();
 assert.deepEqual(r.qty(),['8','0','2']);assert.match(r.bar(),/ya estan puestas/);
 // No usarlo -> cuenta de la app; despues volver a usarlo
 r.click('.piloto-acc button');await tick();await tick();
 assert.deepEqual(r.qty(),['4','3','2']);assert.match(r.bar(),/No lo estas usando/);
 r.click('.piloto-acc button');await tick();await tick();
 assert.deepEqual(r.qty(),['7','0','2']);
 // Empezar de nuevo = volver a lo del piloto
 r.click('.plus');r.click('#draft-reset');await tick();await tick();assert.deepEqual(r.qty(),['7','0','2']);
 // Revision propia de antes del borrador: manda la de Tati
 const own=page();own.w.fetch=async url=>({ok:true,json:async()=>url.includes('/faltaron')?{items:[]}:url.includes('/borradores')?{pedidos:[]}:data});
 own.click('#btn-load');await tick();await tick();own.click('.plus');
 const o=page(own.saved());o.click('#btn-load');await tick();await tick();
 assert.deepEqual(o.qty(),['5','3','2']);assert.match(o.bar(),/Tenes tu propia revision/);
 // Borrador de otra semana: no se muestra
 const s=page({},borr('2'));s.click('#btn-load');await tick();await tick();
 assert.equal(s.bar(),'');assert.deepEqual(s.qty(),['4','3','2']);
 // Sin borrador o si falla: igual que siempre
 const f=page();f.w.fetch=async url=>url.includes('/borradores')?{ok:false,json:async()=>({})}:({ok:true,json:async()=>url.includes('/faltaron')?{items:[]}:data});
 f.click('#btn-load');await tick();await tick();assert.equal(f.bar(),'');assert.deepEqual(f.qty(),['4','3','2']);
 // Pedido a un proveedor (como arma Tati): se ve el borrador de ESE proveedor, sin importar la semana
 let hs = fs.readFileSync(root+'app/templates/orders/index.html','utf8');
 hs = hs.slice(hs.indexOf('<div class="controls" id="controls"')).replace(/<div class="seg" data-group="week">[\s\S]*?{% endfor %}\s*<\/div>/,'');
 hs = hs.replace(/<div class="controls" id="puntual">[\s\S]*?{% endif %}/,'').replace(/<div class="stock-banner[\s\S]*?{% endif %}/,'');
 hs = hs.replace(/{{ selected_mode }}/g,'supplier').replace(/{{ draft_user }}/g,'tati').replace(/{{ draft_period }}/g,'2026-12').replace(/{%[\s\S]*?%}/g,'').replace(/{{[\s\S]*?}}/g,'');
 const sup = async (prov) => {
  const dom=new JSDOM(hs,{url:'https://test/orders?mode=supplier&supplier='+prov,runScripts:'outside-only'});const w=dom.window;w.alert=()=>{};w.confirm=()=>true;
  const dA={items:data.items.slice(0,2)};
  w.fetch=async url=>({ok:true,json:async()=>url.includes('/suppliers')?{suppliers:['A','C']}:url.includes('/faltaron')?{items:[]}:url.includes('/borradores')?borr('3'):dA});
  w.eval(source);await tick();await tick();
  await tick();await tick();await tick();
  return {qty:[...w.document.querySelectorAll('.qin')].map(q=>q.value),bar:w.document.querySelector('.piloto-bar')?.textContent||''};
 };
 const sa=await sup('A');assert.deepEqual(sa.qty,['7','0']);assert.match(sa.bar,/preparo este pedido el 14\/12 08:10 \(stock del 14\/12 05:04\)\./);
 const sc=await sup('C');assert.equal(sc.bar,'');assert.deepEqual(sc.qty,['4','3']);
 console.log('PASS: applies pilot qty, reasons, extras, keeps Tati edits, opt-out/in, reset, own draft wins, other week, fetch fail, supplier mode');
})();

const http=require("http");
const PORT=Number(process.argv[2]), BASE=process.argv[3];
const get=(p)=>new Promise((res,rej)=>{http.get(`http://127.0.0.1:${PORT}${p}`,(r)=>{let d="";r.on("data",c=>d+=c);r.on("end",()=>{try{res(JSON.parse(d))}catch(e){res(d)}})}).on("error",rej)});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
function cmd(ws,id,m,p){return new Promise(res=>{const h=e=>{const r=JSON.parse(e.data);if(r.id===id){ws.removeEventListener("message",h);res(r)}};ws.addEventListener("message",h);ws.send(JSON.stringify({id,method:m,params:p}))})}
const EXPR=`(function(){
  var out=[];
  var inputs = document.querySelectorAll('input[name^="quantity"], input.js_quantity, .js_quantity');
  if(!inputs.length) return JSON.stringify({vacio:true, html: document.body.innerHTML.slice(0,600)});
  inputs.forEach(function(qi){
    var row=qi.closest('tr,.o_cart_product,li'); if(!row) return;
    var nm=row.querySelector('.td-product_name,h6,a[href*="/shop/"]');
    var nombre=String((nm&&nm.textContent)||'').replace(/\s+/g,' ').trim();
    // el id del producto sale del name del input: quantity-<line_id>, o de data-product-id
    var pid = row.getAttribute('data-product-id') || '';
    if(!pid){ var inp=row.querySelector('input[name="product_id"]'); if(inp) pid=inp.value; }
    if(!pid){ var a=row.querySelector('a[href*="/shop/"]'); if(a){ var m=(a.getAttribute('href')||'').match(/-(\d+)(?:[?#\/]|$)/); if(m) pid=m[1]; } }
    out.push({nombre:nombre.slice(0,60), cant:Number(qi.value)||0, pid:String(pid), input:qi.getAttribute('name')});
  });
  return JSON.stringify(out);
})()`;
(async()=>{
  const v=await get("/json/version");const bws=new WebSocket(v.webSocketDebuggerUrl);
  await new Promise(r=>bws.onopen=r);
  const t=await cmd(bws,1,"Target.createTarget",{url:BASE+"/shop/cart"});const tid=t.result.targetId;
  await sleep(14000);const tabs=await get("/json");
  const pws=new WebSocket(tabs.find(x=>x.id===tid).webSocketDebuggerUrl);
  await new Promise(r=>pws.onopen=r);
  const r=await cmd(pws,10,"Runtime.evaluate",{expression:EXPR,returnByValue:true});
  console.log(r.result.result.value);
  try{pws.close()}catch(e){}
  await cmd(bws,99,"Target.closeTarget",{targetId:tid});process.exit(0);
})();

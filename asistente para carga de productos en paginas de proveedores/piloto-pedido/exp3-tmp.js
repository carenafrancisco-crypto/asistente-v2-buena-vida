const http=require("http");
const PORT=Number(process.argv[2]), BASE=process.argv[3];
const get=(p)=>new Promise((res,rej)=>{http.get(`http://127.0.0.1:${PORT}${p}`,(r)=>{let d="";r.on("data",c=>d+=c);r.on("end",()=>{try{res(JSON.parse(d))}catch(e){res(d)}})}).on("error",rej)});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
function cmd(ws,id,m,p){return new Promise(res=>{const h=e=>{const r=JSON.parse(e.data);if(r.id===id){ws.removeEventListener("message",h);res(r)}};ws.addEventListener("message",h);ws.send(JSON.stringify({id,method:m,params:p}))})}
function llamar(params){
  return `(async function(){
    try{
      var r = await fetch('/shop/cart/update_json', {method:'POST',credentials:'include',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({jsonrpc:'2.0',method:'call',params:${JSON.stringify(params)}})});
      var j = await r.json();
      var res = (j&&j.result)||{};
      return JSON.stringify({quantity:res.quantity, cart_quantity:res.cart_quantity,
        aviso:(res.notification_info&&res.notification_info.warning)||'', error: j.error?String(j.error.message||j.error.data&&j.error.data.message).slice(0,160):''});
    }catch(e){return JSON.stringify({error:String(e)})}
  })()`;
}
(async()=>{
  const v=await get("/json/version");const bws=new WebSocket(v.webSocketDebuggerUrl);
  await new Promise(r=>bws.onopen=r);
  const t=await cmd(bws,1,"Target.createTarget",{url:BASE+"/shop"});const tid=t.result.targetId;
  await sleep(9000);const tabs=await get("/json");
  const pws=new WebSocket(tabs.find(x=>x.id===tid).webSocketDebuggerUrl);
  await new Promise(r=>pws.onopen=r);
  const pruebas=[
    ["3424 add", {product_id:3424, add_qty:2}],
    ["3424 set", {product_id:3424, set_qty:2}],
    ["3723 add", {product_id:3723, add_qty:2}],
    ["3723 set", {product_id:3723, set_qty:2}],
  ];
  let id=10;
  for(const [etiqueta,p] of pruebas){
    const r=await cmd(pws,id++,"Runtime.evaluate",{expression:llamar(p),returnByValue:true,awaitPromise:true});
    console.log(`  ${etiqueta.padEnd(18)} -> ${r.result.result.value}`);
    await sleep(900);
  }
  // dejarlo como estaba
  const fin=await cmd(pws,id++,"Runtime.evaluate",{expression:llamar({product_id:3424,add_qty:0}),returnByValue:true,awaitPromise:true});
  console.log('  vuelto a cero    -> '+fin.result.result.value);
  try{pws.close()}catch(e){}
  await cmd(bws,99,"Target.closeTarget",{targetId:tid});process.exit(0);
})();

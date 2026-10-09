const http=require("http"); const fs=require("fs");
const PORT=Number(process.argv[2]), BASE=process.argv[3], RUTA=process.argv[4], OUT=process.argv[5];
const get=(p)=>new Promise((res,rej)=>{http.get(`http://127.0.0.1:${PORT}${p}`,(r)=>{let d="";r.on("data",c=>d+=c);r.on("end",()=>{try{res(JSON.parse(d))}catch(e){res(d)}})}).on("error",rej)});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
function cmd(ws,id,m,p){return new Promise(res=>{const h=e=>{const r=JSON.parse(e.data);if(r.id===id){ws.removeEventListener("message",h);res(r)}};ws.addEventListener("message",h);ws.send(JSON.stringify({id,method:m,params:p}))})}
(async()=>{
  const v=await get("/json/version");const bws=new WebSocket(v.webSocketDebuggerUrl);
  await new Promise(r=>bws.onopen=r);
  const t=await cmd(bws,1,"Target.createTarget",{url:BASE+RUTA});const tid=t.result.targetId;
  await sleep(15000);const tabs=await get("/json");
  const tab=tabs.find(x=>x.id===tid);
  console.log("  url final: "+tab.url);
  console.log("  titulo   : "+tab.title);
  const pws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise(r=>pws.onopen=r);
  await cmd(pws,9,"Emulation.setDeviceMetricsOverride",{width:1400,height:1600,deviceScaleFactor:1,mobile:false});
  await sleep(2000);
  const r=await cmd(pws,10,"Page.captureScreenshot",{format:"png",captureBeyondViewport:true,clip:{x:0,y:0,width:1400,height:1600,scale:2}});
  fs.writeFileSync(OUT,Buffer.from(r.result.data,"base64"));
  console.log("  foto: "+OUT);
  try{pws.close()}catch(e){}
  await cmd(bws,99,"Target.closeTarget",{targetId:tid});process.exit(0);
})();

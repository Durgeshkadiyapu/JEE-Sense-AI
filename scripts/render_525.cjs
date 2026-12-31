// Offline renderer. No solutions or keys enter the question image.
const path=require("node:path"),fs=require("node:fs");
const {chromium}=require("../frontend/node_modules/playwright-core");
const source=path.resolve(process.argv[2]),dest=path.resolve(process.argv[3]);
const bank=JSON.parse(fs.readFileSync(path.join(source,"bank.json"),"utf8"));
const font=fs.readFileSync(path.join(__dirname,"../frontend/node_modules/@fontsource-variable/dm-sans/files/dm-sans-latin-wght-normal.woff2")).toString("base64");
const art=k=>k?fs.readFileSync(path.join(source,"figures",k+".svg"),"utf8"):"";
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 try{
 fs.mkdirSync(dest,{recursive:true});
 const page=await b.newPage({offline:true,viewport:{width:1190,height:1600}});
 await page.setContent(`<style>@font-face{font-family:DM;src:url(data:font/woff2;base64,${font});font-weight:100 1000}
 body{margin:0;background:white;color:#103e34;font:610 34px/1.43 DM,'Cambria Math',sans-serif}article{padding:20px}
 aside{background:#f6f8ef;border-radius:16px;margin-top:24px}svg{width:850px;display:block;margin:auto}
 section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px;margin-top:24px}
 .long{grid-template-columns:1fr}div{border:2px solid #dae3df;border-radius:16px;display:flex;align-items:center;gap:18px;padding:13px 18px;font-size:32px}b{display:grid;place-items:center;flex:none;color:#126247;border:2px solid #bbdbce;border-radius:50%;height:48px;width:48px;font-size:29px}
 div svg{width:388px;margin:0}
 </style><article></article>`);
 const layout={};
 for(const {id,stem,options,figure,option_figures} of bank){
   const info=await page.evaluate(async ({stem,options,plot,graphs})=>{
     const el=document.querySelector("article");
     el.textContent=stem;
     if(plot){const aside=document.createElement("aside");aside.innerHTML=plot;el.append(aside);}
     if(options.length){
       const section=document.createElement("section");
       section.className=options.some(s=>s.length>24)?"long":"";
       options.forEach((s,i)=>{
         const c=document.createElement("div"),tag=document.createElement("b");
         tag.textContent=i+1;c.append(tag);
         if(graphs[i])c.insertAdjacentHTML('beforeend',graphs[i]);else c.append(document.createTextNode(s));
         section.append(c);
       });
       el.append(section);
     }
     await document.fonts.ready;
     if(el.offsetHeight>1600||el.scrollWidth>1190||[...document.querySelectorAll("div")].some(c=>c.scrollWidth>c.clientWidth+1))throw Error(stem);
     return {height:el.offsetHeight,options:[...document.querySelectorAll("div")].map(c=>{
       const r=c.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(Math.round);
     })};
   },{stem,options,plot:art(figure),graphs:option_figures.map(art)});
   await page.screenshot({path:path.join(dest,id+".png"),clip:{x:0,y:0,width:1190,height:info.height}});
   layout[id]=info;
   if(Object.keys(layout).length%100===0)console.log(Object.keys(layout).length);
 }
 fs.writeFileSync(path.join(dest,"layout.json"),JSON.stringify(layout));
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});

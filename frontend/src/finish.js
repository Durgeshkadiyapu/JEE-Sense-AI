export function submission({preview=false,auto=false,answered=0,total=75,label='JEE Main',onScore}){
 const stage=document.createElement('dialog')
 stage.id='finale';stage.setAttribute('aria-labelledby','finishTitle')
 const replay='<svg class="ic" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10a9 9 0 1 1 2 8M3 4v6h6"/></svg>'
 stage.innerHTML='<div class="fhead">'+'<div class="brand">JEE Sense AI</div>'+'<button id="fast">Skip animation</button></div><div class="scene"><canvas aria-hidden="true"></canvas><div class="copy"><h2 id="finishTitle">Test <span>submitted!</span></h2><p></p><div class="buttons"><button class="yellow" id="score">'+(preview?'Open mock test':'View score')+' →'+'</button><button class="secondary" id="again">'+replay+' Replay</button></div></div></div>'
 stage.querySelector('p').textContent=preview?'Submission preview · JEE Sense AI':(auto?'Time’s up · ':'')+label+' · '+answered+' of '+total+' answered'
 document.body.append(stage);stage.showModal()
 const canvas=stage.querySelector('canvas'),c=canvas.getContext('2d'),fast=stage.querySelector('#fast'),score=stage.querySelector('#score'),reduce=matchMedia('(prefers-reduced-motion: reduce)')
 const {PI,sin,cos,pow,abs,max,min,sqrt}=Math,tau=PI*2
 let raf,start,t,skipped=false,ready=false,seed=8911
 const rnd=()=>((seed=seed*16807%2147483647)/2147483647),cl=x=>max(0,min(1,x)),out=x=>1-pow(1-cl(x),3),smooth=x=>cl(x)**2*(3-2*cl(x)),back=x=>1+2.6*(cl(x)-1)**3+1.6*(cl(x)-1)**2
 const colors=['#ffda54','#ffed94','#66c8a3','#fffdf1','#f0a839']
 const bits=Array.from({length:87},(_,i)=>({v:155+rnd()*370,angle:rnd()*2.65+.24,z:rnd(),delay:rnd()*.29,spin:rnd()*7+3,h:3+rnd()*8,color:colors[i%5]}))
 function grad(x,y,u,v,...colors){let g=c.createLinearGradient(x,y,u,v);colors.forEach((a,i)=>g.addColorStop(i/(colors.length-1),a));return g}
 function path(points,fill,stroke,w=1){c.beginPath();for(let p of points)c.lineTo(...p);if(fill){c.closePath();c.fillStyle=fill;c.fill()}if(stroke){c.strokeStyle=stroke;c.lineWidth=w;c.stroke()}}
 function oval(x,y,a,b,color){c.beginPath();c.ellipse(x,y,a,b,0,0,tau);c.fillStyle=color;c.fill()}
 function halo(x,y,r,color){let g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,'#ffdf5200');oval(x,y,r,r,g)}
 function sparkle(x,y,size,color){c.save();c.translate(x,y);c.scale(size,size);c.beginPath();c.moveTo(0,-1.2);c.quadraticCurveTo(.12,-.1,.95,0);c.quadraticCurveTo(.12,.1,0,1.2);c.quadraticCurveTo(-.12,.1,-.95,0);c.quadraticCurveTo(-.12,-.1,0,-1.2);c.fillStyle=color;c.fill();c.restore()}
 function dust(front){
 for(const b of bits){
 if((b.z>.5)!==front)continue
 const a=t-1.18-b.delay
 if(a<0||a>2.8)continue
 let z=1+(b.z-.4)*a*.46,x=b.v*cos(b.angle)*a*z,y=325-b.v*sin(b.angle)*a+136*a*a
 c.save();c.translate(x,y);c.rotate(a*b.spin);c.globalAlpha=cl((2.6-a)*1.4)*cl(a*7);c.scale(z*cos(a*b.spin),z);c.fillStyle=b.color;c.fillRect(-2,-b.h*.5,4,b.h);c.restore()
 }}
 function chalk(){
 c.save();c.globalAlpha=.7*smooth(t/1.3)
 for(let i=0;i<65;i++){const x=sin(i*748.3)*445,y=(cos(i*43.3)+1)*224;oval(x,y,1,1,'#f4f5d87a')}
 const e=(x,y,w,h,r)=>{c.beginPath();c.ellipse(x,y,w,h,r,0,tau);c.stroke()}
 c.strokeStyle='#b0d8bc77';c.lineWidth=1.7;c.setLineDash([2,3]);for(let i=0;i<3;i++)e(-261,165,44,14,i*PI/3+t*.03)
 oval(-261,165,4,4,'#a6cfaf')
 const hex=Array.from({length:7},(_,i)=>[259+32*cos(i*PI/3+.3),159+32*sin(i*PI/3+.3)])
 path(hex,null,'#c0e0c999',2);for(let i=0;i<6;i+=2)path(hex.slice(i,i+2).map(([x,y])=>[259+.79*(x-259),159+.79*(y-159)]),null,'#c0e0c999',2)
 path([hex[5],[304,123]],null,'#c0e0c999',2)
 c.setLineDash([5,9]);c.beginPath();c.moveTo(-430,314);c.bezierCurveTo(-314,217,-308,332,-350,310);c.bezierCurveTo(-403,281,-289,245,-216,302);c.stroke()
 c.beginPath();c.moveTo(218,282);c.bezierCurveTo(363,318,298,200,397,224);c.stroke()
 c.restore()}
 function book(){
 const a=out(t/.74),open=smooth((t-.3)/.93),ry=(1-open)*-.68+.09*sin(2*t)*Math.exp(-t*.6)+.028*cos(t),rx=.50+.56*(1-open)+.035*sin(t*1.9),s=.4+.60*a
 const P=(x,y,z)=>{let u=x*cos(ry)+z*sin(ry),v=z*cos(ry)-x*sin(ry),d=1300/(1300-v*cos(rx)+y*sin(rx));return [u*d*s,367+146*(1-a)+s*d*(y*cos(rx)+v*sin(rx))]}
 const leaf=(dir,angle,height,offset=0,extra=0,thick=0)=>{
 const p=(u,z,h=0)=>{const bend=angle+Math.sin(angle)*.25*(1-u),wide=(178+extra)*u,rise=sin(PI*u)*(height+6)+height*(.26*u)
 return P(dir*(wide*cos(bend)-rise*sin(bend)),offset+h-wide*sin(bend)-rise*cos(bend),z*(103+extra*.55))}
 const edge=(z,h=0)=>Array.from({length:25},(_,i)=>p(i/24,z,h))
 const shape=(h=0)=>edge(-1,h).concat(edge(1,h).reverse())
 let end=p(1,1),mid=p(0,1),cover=!!extra
 if(thick){
 path([...edge(1),...edge(1,thick).reverse()],cover?'#0b634e':grad(...mid,...end,'#978464','#e0c790','#fff3cb','#e4c790'),null)
 path([p(1,-1),p(1,1),p(1,1,thick),p(1,-1,thick)],cover?'#0b5945':'#e3c78e')
 if(!cover)for(let k=3;k<thick;k+=3)path(edge(1,k),null,'#80613766',.8)
 }
 const paper=cover?grad(...mid,...end,'#29906d','#7bd0a4'):grad(...mid,...end,'#c8b88e','#fff6d8','#fffef4','#fff9e6','#f4e5bc')
 path(shape(),paper,cover?'#8bd3b2':'#fffbea',1)
 if(cover)return
 for(let k=0;k<8;k++){let z=-.7+k*.18
 path(Array.from({length:17},(_,i)=>p(.13+i*(k%3===1?.032:.045),z)),null,k===0?'#577a69aa':'#837c635c',k===0?3:1.6)}
 if(dir===1&&angle<.1&&thick){path([p(.67,-1,-1),p(.8,-1,-1),p(.8,1,-1),p(.8,1.27,12),p(.74,1.17,9),p(.67,1.26,12),p(.67,1,-1)],grad(0,305,0,455,'#ffcd33','#ffdf5a','#cc7311'))}
 }
 c.save();c.globalAlpha=a;c.filter='blur(10px)';oval(0,437,183*a,15,'#05292088');c.restore()
 const angle=(1-open)*1.34
 for(let dir of [-1,1]){leaf(dir,angle,15,19,13,7);leaf(dir,angle,16,0,0,18)}
 for(let j=0;j<5;j++){let u=smooth((t-.43-.117*j)/.72);if(u>0&&u<1)leaf(1,angle+(PI-2*angle)*u,16+8*sin(PI*u),-j*.8-1)}
 c.save();c.globalAlpha=.19*smooth((t-1)/.6);c.filter='blur(9px)';oval(0,350,72,14,'#644122');c.restore()
 }
 function starPath(r){
 const p=new Path2D(),pts=Array.from({length:10},(_,i)=>[(i%2?.57:1)*r*sin(i*PI/5),-(i%2?.57:1)*r*cos(i*PI/5)])
 const near=(i,j)=>pts[i].map((v,k)=>v+(pts[(i+j+10)%10][k]-v)*(i%2?.095:.235))
 p.moveTo(...near(0,-1));for(let i=0;i<10;i++){p.lineTo(...near(i,-1));p.quadraticCurveTo(...pts[i],...near(i,1))}p.closePath();return p
 }
 const star=starPath(125)
 function mascot(){
 const u=t-1.08;if(u<=0)return
 const scale=back(u/.77),yaw=-1.15*(1-out(u/.95))+.18*sin(2.4*u),rise=out(u/.68),Z=cos(yaw)
 const y=351-143*rise-26*sin(PI*cl(u/.8))+5*sin(3*u)
 c.save();c.translate(0,y);c.rotate(-.45*(1-rise)+.067*sin(u*2.1));c.scale(scale,scale)
 for(let i=28;i>=0;i-=2){
 c.save();c.translate(sin(yaw)*i,i*.32);c.scale(Z,1);c.fillStyle=i?grad(-110,-80,70,100,'#f6ba30','#db7813','#fac246','#bf6311'):grad(-30,-115,13,100,'#fff9a1','#ffe857','#ffd137','#ffaf1c')
 c.fill(star);if(!i){c.lineWidth=3;c.strokeStyle='#ffed75';c.stroke(star);c.clip(star);let g=c.createRadialGradient(-34,-63,9,0,-8,126);g.addColorStop(0,'#fff8ac80');g.addColorStop(.68,'#ffe93e00');g.addColorStop(1,'#f3791088');c.fillStyle=g;c.fillRect(-140,-130,280,270)}
 c.restore()}
 c.scale(Z,1);c.translate(-sin(yaw)*16,0)
 c.lineCap='round';path([[-89,-27],[-68,-31]],null,'#fffac8',6)
 for(let i of [-1,1]){
 let x=i*35,blink=1-.97*Math.exp(-((u-1.28)**2)/.004)
 oval(i*54,15,12,6,'#fa8753aa')
 if(blink>.3){oval(x,-7,9,15*blink,'#163f35');oval(x-2,-13,3,3,'#ffffff')}else{c.beginPath();c.arc(x,-4,8,PI,2*PI);c.strokeStyle='#153c32';c.lineWidth=4;c.stroke()}
 }
 c.beginPath();c.moveTo(-14,9);c.quadraticCurveTo(0,15,14,9);c.bezierCurveTo(13,32,-13,32,-14,9);c.fillStyle='#103f36';c.fill();c.save();c.clip();oval(2,26,11,6,'#f18760');c.restore()
 c.restore()
 if(u<.34)return
 const land=back((u-.34)/.62),f=1-land
 c.save();c.translate(0,y-102-155*f);c.rotate(-.11-.4*f+.04*sin(u*2.1));c.scale(scale,scale)
 const A=.32+.15*f,ry=.53+.5*f
 const p=(x,z,h=0)=>[(x*cos(ry)-z*sin(ry)),(x*sin(ry)+z*cos(ry))*A+h]
 const tile=h=>[p(-70,-70,h),p(70,-70,h),p(70,70,h),p(-70,70,h)]
 c.beginPath();c.moveTo(-53,-7);c.lineTo(-51,43);c.quadraticCurveTo(0,27,51,43);c.lineTo(53,-7);c.fillStyle=grad(-53,0,53,0,'#0e3934','#21584c','#07251f');c.fill()
 path(tile(7),'#082720','#518e74',1.5);path(tile(0),grad(-70,-30,40,34,'#508571','#246456','#153f37'),'#78ae93',1.6)
 let rope=p(70,-15),X=rope[0]+8+13*sin(6*u)*Math.exp(-u*.7),Y=rope[1]+47
 path([[0,0],rope,[X,Y]],null,'#ffd04b',3.5);oval(0,0,7,4,'#ffdb5b');oval(X,Y,5,5,'#ffed99')
 path([[X-3,Y+4],[X+3,Y+4],[X+7,Y+28],[X-7,Y+28]],grad(X-7,Y,X+7,Y,'#ed9e16','#ffea82','#ef9110'));c.restore()
 }
 function draw(){
 const W=canvas.clientWidth,H=canvas.clientHeight;if(!W||!H)return
 const d=min(devicePixelRatio||1,2),r=min(W/600,H/480)
 if(canvas.width!==Math.round(W*d)||canvas.height!==Math.round(H*d)){canvas.width=Math.round(W*d);canvas.height=Math.round(H*d)}
 c.setTransform(d*r,0,0,d*r,W*d/2,H*d/2);c.clearRect(-800,-300,1600,600);c.translate(0,-240);c.lineJoin='round';c.lineCap='round'
 chalk();halo(0,240,245,'#ffdd482a');dust(false);book();mascot();dust(true)
 ;[[-159,109,13],[167,181,18],[-192,248,9],[132,66,8],[213,243,6],[-115,288,8],[301,72,6],[-338,220,7]].forEach(([x,y,s],i)=>{let v=back((t-1.25-.07*i)/.55);sparkle(x,y,s*v*(.84+.19*sin(4*t+i)),i%2?'#ffda55':'#fff5bf')})
 }
 function reveal(){ready=true;stage.classList.add('ready');fast.hidden=true;score.focus({preventScroll:true})}
 function animate(now){t=(now-start)/1000;draw();if(t>=2.24&&!ready)reveal();if(t<6.5)raf=requestAnimationFrame(animate)}
 function still(){cancelAnimationFrame(raf);t=5.5;draw();reveal()}
 function run(){cancelAnimationFrame(raf);stage.classList.remove('ready');ready=false;fast.hidden=false;start=performance.now();if(reduce.matches||document.documentElement.dataset.reduce==="true")still();else{fast.focus({preventScroll:true});raf=requestAnimationFrame(animate)}}
 function exit(){cancelAnimationFrame(raf);window.removeEventListener('resize',draw);stage.close();stage.remove();onScore()}
 stage.oncancel=e=>{e.preventDefault();if(ready)exit();else still()}
 score.onclick=exit;fast.onclick=still;stage.querySelector('#again').onclick=run;window.addEventListener('resize',draw);run()
}

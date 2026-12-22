const $=s=>document.querySelector(s),modal=$('dialog'),subjects=['Physics','Chemistry','Mathematics']
const bank=[
[['Kinematics','A ball is thrown vertically upwards at 20 m/s. How long does it take to reach its highest point? Take g = 10 m/s².',['1 s','2 s','4 s','10 s'],1,'At the top, velocity is zero. Using v = u − gt gives 0 = 20 − 10t, so t = 2 s.','What is the velocity at the highest point?'],
['Kinematics','How high does the same ball rise above its launch point?',['10 m','40 m','20 m','80 m'],2,'Using v² = u² − 2gh gives h = 400/20 = 20 m.','Use the equation of motion that eliminates time.'],
['Mechanics','A 2 kg body accelerates at 3 m/s². What is the magnitude of the net force?',['6 N','3 N','1.5 N','9 N'],0,'Newton’s second law gives F = ma = 2 × 3 = 6 N.']],
[['Chemical bonding','Which molecule has a trigonal pyramidal shape?',['BF₃','CH₄','NH₃','CO₂'],2,'Nitrogen in NH₃ has three bonding pairs and one lone pair. The lone pair gives the molecule its pyramidal shape.','Look for three bonds and one lone pair on the central atom.'],
['Chemical bonding','Which molecule has the smallest bond angle?',['H₂O','NH₃','CH₄','BF₃'],0,'Two lone pairs compress the H–O–H angle to about 104.5°, smaller than 107°, 109.5° and 120°.','More lone pairs can squeeze bonding pairs closer together.'],
['Atomic structure','What is the maximum number of electrons in the n = 3 shell?',['6','8','18','32'],2,'A shell can hold 2n² electrons. For n = 3, that is 18.']],
[['Quadratics','If α and β are the roots of x² − 5x + 6 = 0, what is α² + β²?',['25','13','11','19'],1,'The roots sum to 5 and multiply to 6. So (α + β)² − 2αβ = 25 − 12 = 13.','Expand the square of the sum of the roots.'],
['Quadratics','If α and β are the roots of x² − 5x + 6 = 0, what is 1/α + 1/β?',['6/5','1/6','5/6','1/5'],2,'With a common denominator, the sum becomes (α + β)/αβ = 5/6.','Combine the fractions before substituting values.'],
['Calculus','If f(x) = x³ − 2x, what is f′(2)?',['4','6','8','10'],3,'The power rule gives f′(x) = 3x² − 2. At x = 2, this is 10.']]]
function show(label,html){$('#label').textContent=label;$('#body').innerHTML=html;if(!modal.open)modal.showModal();modal.scrollTop=0}
const texture=$('#texture');texture.width=1550;texture.height=820
const ctx=texture.getContext('2d'),noise=ctx.createImageData(1550,820)
for(let i=0;i<noise.data.length;i+=4){noise.data[i]=noise.data[i+1]=noise.data[i+2]=Math.random()*170;noise.data[i+3]=Math.random()*195}
ctx.putImageData(noise,0,0)
const icon=(d,w=20)=>`<svg width="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`
$('.stats').innerHTML=[
['—','Reviewed questions','M4 6L17 3l3 16-13 2z M8 9l6-1M9 12l6-1M10 15l3-.5M1 8l2 12'],
['—','Years of papers','M3 5h18v16H3zM7 3v4m10-4v4M3 10h18M7 14h1m3 0h1m3 0h1M7 17h1m3 0h1'],
['—','Chapters covered','M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20M5 9l4 1m-4 3 4 1m6-4 4-1m-4 5 4-1'],
['—','Core subjects','M12 2L23 8 12 14 1 8ZM2 12L12 18 22 12M2 16L12 22 22 16']
].map(([n,l,d])=>'<div class="stat">'+icon(d,42)+'<div><b>'+n+'</b><p>'+l+'</p></div></div>').join('')
$('#menu').onclick=()=>$('#menu').setAttribute('aria-expanded',$('nav').classList.toggle('open'))
$('nav').onclick=()=>{$('nav').classList.remove('open');$('#menu').setAttribute('aria-expanded','false')}
bank[0][0]=['Projectile motion','A ball is launched at 20 m/s at 30° above level ground. How long is it airborne? (g = 10 m/s²)',['1 s','2 s','3 s','4 s'],1,'The vertical speed starts at 20 sin 30° = 10 m/s. It takes 1 s to reach the top and 1 s to come down.','Use the vertical component of velocity. Time up equals time down.']
const symbols=['M12 11h.1M5 5C1 9 15 23 19 19S9 1 5 5ZM19 5C23 9 9 23 5 19S15 1 19 5Z','M8 3h8M10 3v7L4 20q0 1 1 1h14q1 0 1-1l-6-10V3M8 14h8','M3 12h4l3 8 5-16h7M15 12l6 6m0-6-6 6']
function options(q,pick,done,fn){return '<div class="options">'+q[2].map((v,i)=>`<button aria-pressed="${pick===i}" class="${done&&i===q[3]?'good':pick===i?done?'bad':'selected':''}" ${done?'disabled':''} onclick="${fn}(${i})"><b>${'ABCD'[i]}</b>${v}</button>`).join('')+'</div>'}
bank[0][1]=['Projectile motion','A ball leaves level ground at 20 m/s at 30° above the horizontal. What is its maximum height? (g = 10 m/s²)',['5 m','10 m','15 m','20 m'],0,'The initial vertical speed is 10 m/s. At the top it is zero, so h = 10² / (2 × 10) = 5 m.','Use the vertical speed in h = vᵧ² / (2g).']
const key='jee-sense.chalk.2',quiz=$('#quiz')
const fresh=()=>({pick:-1,done:false,hint:false})
let attempts=Array.from({length:6},fresh),sub=0,round=0,frame,view=0
try{
 const saved=JSON.parse(localStorage.getItem(key))
 if(saved?.a?.length===6&&saved.a.every(x=>Number.isInteger(x.pick)&&x.pick>=-1&&x.pick<4&&(!x.done||x.pick>=0))&&[0,1,2].includes(saved.s)&&[0,1].includes(saved.r)){
 attempts=saved.a;sub=saved.s;round=saved.r
 }
}catch{}
const state=(i=sub,r=round)=>attempts[i+3*r]
const count=()=>attempts.slice(0,3).filter(x=>x.done).length
const correct=(i,r=0)=>state(i,r).done&&state(i,r).pick===bank[i][r][3]
const focusOn=el=>el?.focus({preventScroll:true})
function save(){
 try{localStorage.setItem(key,JSON.stringify({a:attempts,s:sub,r:round}))}catch{}
}
const announce=t=>$('#announce').textContent=t
function pick(){
 const rows=subjects.map((s,i)=>`<button class="pick" onclick="start(${i})">${icon(symbols[i],27)}<strong>${s}<small>${bank[i][0][0]}</small></strong><em>${state(i,0).done?'Review':state(i,0).pick>=0?'Resume':'Try it'}</em></button>`).join('')
 show('Practice · '+count()+' of 3 complete','<h3>Choose a subject</h3>'+rows+'<p class="note">Try one sample per subject to get a revision plan.</p><div class="row">'+(attempts.some(a=>a.pick>=0||a.hint)?'<button class="text" onclick="confirmReset()">Clear progress</button>':'')+(count()===3?'<button class="btn sm" onclick="summary()">See my plan</button>':'')+'</div>')
}
function confirmReset(){
 show('Practice','<h3>Clear your practice progress?</h3><p>This removes the answers and review plan saved in this browser.</p><div class="row"><button class="text" onclick="pick()">Cancel</button><button class="btn sm" onclick="resetAll()">Clear progress</button></div>')
}
function resetAll(){attempts=Array.from({length:6},fresh);start(0);stepView(0)}
function start(i,r=0){
 modal.close();sub=i;round=r;save();render();focusOn(quiz);if(innerWidth>850&&document.documentElement.dataset.reduce!=="true"&&!matchMedia('(prefers-reduced-motion:reduce)').matches)quiz.animate([{transform:'translateY(5px)',opacity:.9},{transform:'none',opacity:1}],{duration:260})
 if(innerWidth<=850||quiz.getBoundingClientRect().top<0||quiz.getBoundingClientRect().bottom>innerHeight)quiz.scrollIntoView({block:'center'})
}
function resume(){
 if(count()===3)return summary()
 if(innerWidth>850||(!count()&&state().pick<0))return pick()
 if(!state().done)start(sub,round);else next()
}
function choose(i){
 state().pick=i;save()
 quiz.querySelectorAll('.options button').forEach((el,j)=>{
  el.classList.toggle('selected',i===j)
  el.setAttribute('aria-pressed',String(i===j))
 })
 if(!state().hint)$('.feedback').textContent=''
 focusOn($('#quiz .selected'))
}
function check(){
 let a=state()
 if(a.pick<0){$('.feedback').textContent='Choose an answer first, or try a hint.';focusOn($('#quiz .options button'));return}
 a.done=true;a.date=dayNumber();save();render();focusOn($('#quiz .feedback'));announce($('.feedback').textContent);stepView(2)
 if(innerWidth<=850)quiz.scrollIntoView({block:'center'})
}
function next(){
 for(let j=1;j<=3;j++){let i=(sub+j)%3;if(!state(i,0).done)return start(i)}
 summary()
}
function dayNumber(){
 const d=new Date()
 return Date.UTC(d.getFullYear(),d.getMonth(),d.getDate())/86400000
}
function when(day){return day<1?'Due today':day===1?'Tomorrow':'In '+day+' days'}
function planRows(){
 return subjects.map((s,i)=>({i,day:!state(i,0).done?0:state(i,1).done?correct(i,1)?correct(i)?7:3:1:correct(i)?3:1})).map(({i,day})=>{
 const last=state(i,state(i,1).done?1:0)
 return {i,day:day?day+(last.date??dayNumber())-dayNumber():0}
 }).sort((a,b)=>a.day-b.day)
}
function summary(){
 const score=subjects.filter((s,i)=>correct(i)).length
 show('Your revision plan','<h3>'+score+' of 3 correct on your first try</h3><p class="note">Try a follow-up to adjust your next review. Your first score stays the same.</p>'+planRows().map(({i,day})=>`<button class="pick" onclick="start(${i},1)">${icon(symbols[i],24)}<strong>${bank[i][0][0]}<small>${when(day)}</small></strong><em>${state(i,1).done?'Review':'Follow-up'}</em></button>`).join('')+'<button class="text" onclick="pick()">Review first answers</button>')
}
function render(){
 cancelAnimationFrame(frame)
 let q=bank[sub][round],a=state(),ok=correct(sub,round)
 $('header .btn').textContent=count()?'My practice':'Get started'
 $('#primary').textContent=count()===3?'See my plan':count()?'Continue practice':'Start practicing'
 let dots=subjects.map((s,i)=>`<button class="${sub===i?'current':''} ${state(i,0).done?'complete':''}" aria-label="Open ${s}" onclick="start(${i})"><i></i></button>`).join('')
 let feedback=a.done?'<b>'+(ok?'Correct!':'Correct answer · '+q[2][q[3]])+'</b>'+q[4]:a.hint?q[5]:''
 let controls=a.done?`<button class="hint" onclick="start(sub,${1-round})">${round?'First question':'Try a follow-up'}</button><button class="btn sm" onclick="next()">${count()===3?'See my plan':'Next question'}</button>`:`<button aria-expanded="${a.hint}" class="hint" onclick="toggleHint()">${icon('M9 18h6m-5 3h4M9 15c0-2-3-3-3-7a6 6 0 1 1 12 0c0 4-3 5-3 7Z')}${a.hint?'Hide hint':'Get a hint'}</button><button class="btn sm" onclick="check()">Check answer</button>`
 quiz.innerHTML=`<div class="row"><button title="Change subject" class="subject" onclick="pick()">${icon(symbols[sub])}${subjects[sub]}${icon('M6 9l6 6 6-6',14)}</button><div class="dots"><span>${round?'Follow-up':(sub+1)+' / 3'}</span>${dots}</div></div>
 <h3>${q[1]}</h3>
 ${a.done?'':round&&sub!==0?'<div class="formula">'+(sub===1?'H₂O &nbsp; · &nbsp; NH₃ &nbsp; · &nbsp; CH₄ &nbsp; · &nbsp; BF₃':'1/α + 1/β = (α + β) / αβ')+'</div>':'<div class="diagram"><canvas width="720" height="228" aria-label="'+['Projectile follows a parabolic path at a launch angle of 30 degrees','Three bonds with a lone pair','A parabola crossing the x-axis at alpha and beta'][sub]+'"></canvas>'+(sub===0?'<button aria-label="Play trajectory" title="Play trajectory" onclick="play()">'+icon('M8 5l11 7-11 7Z',16)+'</button>':'')+'</div>'}
 ${options(q,a.pick,a.done,'choose')}
 <div tabindex="-1" class="feedback ${a.done?ok?'right':'wrong':''}" aria-live="polite">${feedback}</div>
 <div class="row">${controls}</div>`
 if(!a.done)draw()
}
function toggleHint(){state().hint=!state().hint;save();render();focusOn($('#quiz .hint'));announce($('.feedback').textContent)}
document.addEventListener('click',e=>{if(!e.target.closest('header'))$('nav').onclick()})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape')$('nav').onclick()
 if(e.altKey||e.ctrlKey||e.metaKey||e.repeat)return
 let i='abcd'.indexOf(e.key.toLowerCase())
 if(i<0||e.key.length!==1)return
 let target=modal.open?modal:quiz
 let rect=target.getBoundingClientRect()
 if(rect.top<innerHeight&&rect.bottom>0)target.querySelectorAll('.options button')[i]?.click()
})
function draw(t=.42){
let canvas=$('.diagram canvas');if(!canvas)return;let c=canvas.getContext('2d');c.setTransform(2,0,0,2,0,0);c.clearRect(0,0,360,114)
c.lineWidth=1.8;c.lineCap='round';c.strokeStyle=c.fillStyle='#153d32';c.font='19px Pen'
const path=d=>c.stroke(new Path2D(d)),dot=(x,y,r)=>{c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle='#ffd64c';c.fill();c.stroke()}
if(sub===0){c.translate(12,10);c.scale(.93,.93);
path('M12 91H348 M30 91L129 34l-10 1m10-1-5 9 M72 91Q72 79 66 70')
for(let x=18;x<349;x+=10)path('M'+x+' 92l-5 5')
c.save();c.translate(49,64);c.rotate(-Math.PI/6);c.fillText('20 m/s',0,0);c.restore();c.fillText('30°',79,84)
c.setLineDash([5,6]);path('M30 91Q180 -82.205 330 91');c.setLineDash([]);dot(30,91,3);dot(30+300*t,91-346.41*t*(1-t),9);c.fillStyle='white';c.beginPath();c.arc(27+300*t,88-346.41*t*(1-t),2.4,0,7);c.fill()
}else if(sub===1){path('M180 45L123 78M180 45L237 78M180 45L180 94');c.fillText('••',174,27);dot(180,45,12);for(let x of [123,180,237])dot(x,x===180?94:78,8)}
else{path('M40 70H310M61 15V100M144 10Q201 170 258 10');c.fillText('α',162,65);c.fillText('β',234,65);c.fillText('x',302,75);c.fillText('y',48,15)}
}
function play(){cancelAnimationFrame(frame);if(document.documentElement.dataset.reduce==="true"||matchMedia("(prefers-reduced-motion: reduce)").matches){draw(1);return;}let begin=performance.now();function step(now){let t=Math.min(1,(now-begin)/2000);draw(t);if(t<1)frame=requestAnimationFrame(step)}frame=requestAnimationFrame(step)}
render();document.fonts.load('19px Pen').then(()=>draw()).catch(()=>{if(document.body?.isConnected)draw()})
const steps=[
 ['Pick a question','Choose a subject to try a sample. In the full bank, you can also search by chapter or concept.'],
 ['Check your reasoning','Compare your answer with the worked solution. Then try another question on the same concept.'],
 ['Space out your reviews','Missed topics come back tomorrow. Solve the follow-up correctly and you can wait longer before revisiting them.']
]
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&view===2)stepView(2)})
function stepView(i,clicked=false){
 view=i
 $('#steps').innerHTML=steps.map(([title,desc],j)=>`<button aria-pressed="${i===j}" onclick="stepView(${j},true)"><span>${title}</span>${i===j?'<p>'+desc+'</p>':''}</button>`).join('')
 const n=state(sub,0).done?sub:subjects.findIndex((s,j)=>state(j,0).done),k=n<0?0:n,q=bank[k][0]
 let content=[
 '<small>Sample questions</small><h3>Where would you like to start?</h3>'+subjects.map((s,j)=>`<button class="topic" onclick="start(${j})">${icon(symbols[j],26)}<b>${bank[j][0][0]}</b><span>${state(j,0).done?'Review':s}</span></button>`).join(''),
 '<small>'+(n<0?'Example solution':'Your answer · '+q[2][state(k,0).pick])+'</small><h3>'+q[0]+'</h3><p>'+q[4]+'</p><button class="text" onclick="start('+k+','+(n<0?0:1)+')">'+(n<0?'Try this question':'Try a follow-up')+'</button>',
 '<small>'+(count()?'Your practice':'Example')+' · Revision plan</small><h3>What to review next</h3>'+planRows().map(({i:j,day})=>`<button class="topic" onclick="start(${j},${state(j,0).done?1:0})">${icon(symbols[j],24)}<b>${bank[j][0][0]}</b><span>${!count()?['Tomorrow','In 3 days','In 7 days'][j]:!state(j,0).done?'Try now':when(day)}</span></button>`).join('')
 ]
 $('.sample').innerHTML=content[i]
 if(clicked)focusOn($('#steps [aria-pressed=true]'))
}
stepView(count()?2:0)
let timer,end,ans,idx,running=false
function previewTest(){
 show('Mini mock · 3 minutes','<h3>One question per subject</h3><p>Earn 4 marks for a correct answer, lose 1 for a wrong answer, and score 0 for a skip. You can revisit questions before submitting.</p><p class="note">The clock starts when you begin. Select an answer again to clear it.</p><button class="btn" onclick="begin()">Begin test</button>')
}
function begin(){
 end=Date.now()+180000;ans=[-1,-1,-1];idx=0;running=true
 test();timer=setInterval(tick,250)
}
function tick(){
 let t=Math.ceil((end-Date.now())/1000)
 if(t<=0)return finish(true)
 $('#label').textContent='Mini mock · '+Math.floor(t/60)+':'+String(t%60).padStart(2,'0')+' remaining'
}
function mark(i){if(Date.now()>=end)return finish(true);ans[idx]=ans[idx]===i?-1:i;test();focusOn(modal.querySelectorAll('.options button')[i])}
function test(){
 let q=bank[idx][2]
 show('',`<div class="jumps">${subjects.map((s,i)=>'<button aria-pressed="'+(i===idx)+'" onclick="idx='+i+';test()">'+s+(ans[i]>=0?' ✓':'')+'</button>').join('')}</div><h3>${q[1]}</h3>${options(q,ans[idx],false,'mark')}<div class="row"><button class="text" ${idx?'':'disabled'} onclick="idx--;test()">Back</button><button class="btn sm" onclick="${idx===2?'review()':'idx++;test()'}">${idx===2?'Review test':ans[idx]<0?'Skip':'Next'}</button></div>`)
 tick()
}
function review(){
 let total=ans.filter(a=>a>=0).length
 show('','<h3>'+total+' of 3 answered</h3>'+subjects.map((s,i)=>'<button class="pick" onclick="idx='+i+';test()"><b>'+s+'</b><em>'+(ans[i]<0?'Skipped':'Answer '+'ABCD'[ans[i]])+'</em></button>').join('')+'<div class="row"><button class="text" onclick="test()">Go back</button><button class="btn sm" onclick="finish()">Submit test</button></div>');tick()
}
function finish(expired=false){
 clearInterval(timer);running=false;let score=0
 let review=ans.map((a,i)=>{
 let q=bank[i][2],v=a<0?0:a===q[3]?4:-1;score+=v
 return '<details><summary>'+subjects[i]+' · '+(v===4?'Correct (+4)':a<0?'Skipped (0)':'Incorrect (−1)')+'</summary><p>'+q[1]+'</p><p>Your answer — '+(q[2][a]||'Skipped')+'</p><p><b>Correct answer — '+q[2][q[3]]+'</b></p><p>'+q[4]+'</p></details>'
 }).join('')
 show(expired?'Time up · Results':'Mini mock · Results','<h2>'+score+' / 12</h2><p class="note">Open a subject to review its solution.</p>'+review+'<button class="btn sm" onclick="begin()">Try again</button>')
}
function closeDialog(){
 if(!running)return modal.close()
 show('','<h3>Leave this test?</h3><p>Your mock answers will be lost. The clock is still running.</p><div class="row"><button class="text" onclick="running=false;clearInterval(timer);modal.close()">Leave test</button><button class="btn sm" onclick="test()">Continue test</button></div>');tick()
}
$('.close').onclick=closeDialog
modal.oncancel=e=>{e.preventDefault();closeDialog()}
modal.onclick=e=>{if(e.target===modal){let r=modal.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)closeDialog()}}

fetch('/api/v1/mock/overview').then(async r=>{
 const d=r.ok?await r.json():null
 const original=r.headers.get('X-JEE-Bank')==='original-preview'
 if(!d){ $('.stats').hidden=true;return }
 const chapters=d.chapters.filter(c=>c.count>0).length
 const values=[d.records,Object.keys(d.years).length,chapters,Object.keys(d.subjects).length]
 if(original){
   const labels=document.querySelectorAll('.stat p')
   labels[0].textContent="Original exercises"
   labels[1].textContent="Practice sets"
   document.getElementById('introCopy').textContent="Find your weak spots, practise original JEE-style questions, and get a revision plan that changes as you improve."
 }else document.getElementById('introCopy').textContent="Find your weak spots, solve past JEE questions, and get a revision plan that changes as you improve."
 if(values[1]===1)document.querySelectorAll(".stat p")[1].textContent="Year of papers"
 document.querySelectorAll('.stat b').forEach((el,i)=>el.textContent=values[i].toLocaleString('en-IN'))
 document.getElementById('stats').textContent=original?'This preview uses original exercises. Set years are labels, not exam dates.':'The question explorer includes '+d.records.toLocaleString('en-IN')+' reviewed questions from '+Object.keys(d.years).length+(Object.keys(d.years).length===1?' year.':' years.')

}).catch(()=>{ $('.stats').hidden=true })

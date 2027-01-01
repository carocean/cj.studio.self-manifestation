
(()=>{
const $=id=>document.getElementById(id), pics=['zh','en'].map(l=>Array.from({length:10},(_,i)=>'/downloads/cjm3-021/'+l+'-'+String(i+1).padStart(2,'0')+'.jpg')),root='https://carocean.github.io/',app='/downloads/cjm3-021/icon-cjm3.png',slug='news/2026-12-29-cjm3-neural-field-map.html';
let en=document.documentElement.lang==='en',kit=location.hash==='#research-tools',idx=0,begin=0;
const path={download:'M12 3v12m-5-5 5 5 5-5M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3',play:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M10 8l6 4-6 4z',prev:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7',close:'M6 6l12 12M18 6 6 18',menu:'M3 8h18M3 16h18',code:'M8 6l-6 6 6 6m8-12 6 6-6 6M14 4l-4 16',ok:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M8 12l3 3 5-6'};
const icon=(n,s=20)=>'<svg width="'+s+'" height="'+s+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+path[n]+'"/></svg>';
const t=(a,b)=>en?b:a, base=()=>root+(en?'':'zh/'), page=(p,c,cl='')=>'<a class="'+cl+'" href="'+p+'" target="_blank" rel="noopener">'+c+'</a>';
const scene=()=>t([["观测台主屏", "看小人的即时反应，也看两侧的意向与动力环读数。"], ["神经场全景", "观察 4,716 枚细胞和 120,941 条连接上的活动。"], ["感受野追踪", "放大感受野，追踪这一区域的 260 枚细胞。"], ["细胞间导航", "从 #3833 出发，查看通往 #3998 的连接和送达记录。"], ["第一人称驾驶", "沿 e83350 跟随一枚抑制性脉冲。途中位置按发放与送达时刻插值。"], ["脉冲送达", "在突触处查看门值和送达时刻。"], ["细胞内观察", "查看送达后 25 毫秒内的膜电位、电导和钙状态。"], ["触觉与痛受", "对照小人的反应、触觉读数与痛受记录。"], ["感受与显化", "按时间窗查看感受和显化的变化。"], ["对象场", "查看八个簇的活动与消退记录。"]],[["Main screen", "Watch the avatar respond alongside intention and drive-loop readings."], ["Neural field map", "See activity across 4,716 cells and 120,941 connections."], ["Receptive field", "Zoom in to track the 260 cells of the receptive field."], ["Cell navigation", "Trace the connection from #3833 to #3998 and inspect recorded arrivals."], ["First-person ride", "Follow an inhibitory pulse on e83350. Position is interpolated between firing and arrival."], ["Pulse arrival", "Inspect the gate value and arrival time at the synapse."], ["Inside the cell", "Inspect voltage, conductance and calcium for 25 ms after arrival."], ["Touch and pain", "Compare the avatar’s response with touch and pain readings."], ["Sensing and manifestation", "Review changes across observation windows."], ["Object field", "Inspect activity and decline across eight clusters."]]);
const video=()=> 'https://youtu.be/'+t('Ox_bAwP0EVs','1N_-kZVo_zE');
const details=(name,body)=>'<details><summary>'+name+'</summary><p>'+body+'</p></details>';
const item=(n,d)=>'<div><b>'+n+'</b><span>'+d+'</span></div>';
function appPage(){
return '<section class="hero"><div class="headline"><img src="'+app+'" alt=""><h1>'+t('CJM3 观测台','CJM3 Observatory')+'</h1></div>'+
'<p class="slogan">'+t('从整个神经场，到一枚脉冲。','From an entire neural field to a single pulse.')+'</p>'+
'<div class="actions"><span class="btn pending">'+t('Mac 版暂未开放','Mac download unavailable')+'</span>'+page(video(),'<span>'+t('观看演示','Watch the demo')+'</span>'+icon('play'),'aux')+'</div>'+
'<p class="fine">'+t('需另行加载 CJM3 模型。<span class="unavailable">模型暂未公开。</span>','Requires a separate CJM3 model. Models are not publicly available.')+'</p>'+
'<figure class="gallery"><button class="mac" id="zoom"><span class="screen"><img width="1440" height="900" id="screen" alt=""></span><span class="base"></span></button><button class="arrow prev" id="prev" aria-label="'+t('上一张','Previous')+'">'+icon('prev',22)+'</button><button class="arrow next" id="next" aria-label="'+t('下一张','Next')+'">'+icon('next',22)+'</button>'+
'<figcaption class="legend" aria-live="polite"><b id="frameTitle"></b><p id="frameText"></p></figcaption><div class="pager">'+scene().map((v,i)=>'<button data-n="'+i+'" aria-label="'+v[0]+'"></button>').join('')+'</div></figure></section>'+
'<section class="info"><div class="meta">'+item(t('观测台版本','App version'),'0.21.0')+item(t('系统要求','System'),'macOS 13 '+t('及以上','or later'))+item(t('支持的模型','Supported models'),'<span class="models">CJM3 v1.22 · v1.23 · v1.24</span>')+'</div>'+
'<h2>'+t('关于观测台','About the Observatory')+'</h2>'+
details(t('没有模型，可以使用观测台吗？','Can I observe a field without a model?'),t('可以打开观测台、查看模型支持列表。要运行神经场并观察实时活动，需另行加载匹配的 CJM3 模型。本站不提供模型、微核或演示样本。','You can open the app and check model support. Live observation requires a matching CJM3 model. No model, micro-core or sample data is distributed here.')+' '+page(video(),t('观看 1 分 02 秒演示 ↗','Watch the 1:02 demo ↗')))+
details(t('运行环境','System requirements'),t('支持 Apple 芯片与 Intel Mac。首次准备模型需要 Apple 命令行工具和 Python 3，可能需要联网安装依赖。','For Apple silicon and Intel Macs. Preparing a model requires Apple Command Line Tools and Python 3. Some dependencies may need an internet connection.'))+
details(t('0.21.0 版本说明','What’s new in 0.21.0'),t('在同一张地图上查看神经场、追踪细胞、规划路线。切换到第一人称，慢放传导过程，观察脉冲送达后的细胞活动。','Explore the field, track cells and plan routes on one map. Follow a pulse in slow motion and inspect the receiving cell.')+' '+page(base()+slug,t('阅读完整介绍 ↗','Read the article ↗')))+
details(t('画面与数据说明','About the images'),t('画面来自 CJM3 v1.24 的运行记录，在兼容环境中回放。主屏透明区域使用深色背景。地图采用逻辑布局，沿途位置按发放与送达时刻插值。','Frames come from an actual CJM3 v1.24 run replayed in a compatible environment. The transparent main window is shown against a dark backdrop. The map uses a logical layout with positions interpolated between firing and arrival.'))+'</section>'}
function kitPage(){
 const report=base()+'field-guidance-reproduction.html';
 return '<section id="kit"><div class="kit-mark">'+icon('code',44)+'</div><h1>'+t('场引组式复算工具','Field Guidance Reproduction Kit')+'</h1><p class="slogan">'+t('一键复算，逐项核对。','Run eight programs. Check each result.')+'</p><div class="actions">'+
 page(root+'downloads/FieldGuidance_Reproduction_1.0.0.zip',icon('download')+t('下载工具包','Download kit'),'btn')+page(report,'<span>'+t('查看复算报告','View report')+'</span>'+icon('next',16),'aux')+
 '</div><p class="fine">1.0.0　·　Python 3　·　ZIP</p><div class="report"><div class="sectionHead"><small>'+t('已发布的复算报告','Published results')+'</small>'+page(report,t('报告原文 ↗','Full report ↗'))+'</div><h2>'+t('8 项程序全部通过','8 of 8 programs passed')+'</h2><div class="runs">'+['067','071','093','097','368','378','392','394'].map(n=>'<div><b>'+n+'</b><span>'+icon('ok',17)+t('通过','Passed')+'</span></div>').join('')+'</div><p>'+t('以上为官网已发布的复算结果。下载后可在本机核对。','These are the published results. Download the kit to reproduce them locally.')+'</p></div></section><section class="info"><h2>'+t('工具说明','Kit details')+'</h2>'+
 details(t('工具包内容','What’s included'),t('《场引组式》第五十四篇列出 395 项资源。此工具包用于复算其中八项承重程序。','Chapter 54 lists 395 resources. This kit reproduces eight programs supporting the text.')+' '+page(root+t('zh','en')+'/07-engineering/field-guidance/54.html',t('阅读第五十四篇 ↗','Read Chapter 54 ↗')))+
 details(t('文件校验','File verification'),'SHA-256<br><code>f5d0d170e11026c27ba35757cc11bc99811d5a18270cbd6881d11f1d08d869f3</code>')+'</section>'}
function setFrame(n){
 const len=scene().length;idx=(n+len)%len;
 let [label,desc]=scene()[idx];$('screen').src=pics[+en][idx];$('screen').alt=label;$('frameTitle').textContent=label;$('frameText').textContent=desc;$('zoom').setAttribute('aria-label',t('放大查看','Enlarge')+' '+label);
 document.querySelectorAll('[data-n]').forEach(el=>el.setAttribute('aria-pressed',+el.dataset.n===idx));$('big').src=$('screen').src;$('big').alt=label;$('caption').textContent=label+'   ·   '+(idx+1)+' / '+len}
function toggleMenu(open){$('links').classList.toggle('open',open);$('menu').setAttribute('aria-expanded',open)}
function render(){
 $('lang').hash=kit?'research-tools':'';toggleMenu(false);document.documentElement.lang=t('zh-CN','en');
 $('software').textContent=t('科研软件','Research Software');$('tools').textContent=t('研究工具','Research Tools');$('software').setAttribute('aria-pressed',!kit);$('tools').setAttribute('aria-pressed',kit);
 $('main').innerHTML=kit?kitPage():appPage();document.querySelectorAll('.close').forEach(el=>{el.innerHTML=icon('close');el.setAttribute('aria-label',t('关闭','Close'));el.onclick=()=>el.closest('dialog').close()})
 if(!kit){setFrame(idx);$('prev').onclick=()=>setFrame(idx-1);$('next').onclick=()=>setFrame(idx+1);$('zoom').onclick=()=>$('large').showModal();document.querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>setFrame(+b.dataset.n))}
}
$('menu').onclick=()=>toggleMenu(!$('links').classList.contains('open'));
function select(k){kit=k;history.replaceState(null,'',location.pathname+location.search+(kit?'#research-tools':''));render();window.scrollTo(0,0)}
$('tools').onclick=()=>select(true);$('software').onclick=()=>select(false);$('current').onclick=e=>{e.preventDefault();select(false)};
document.addEventListener('click',e=>{if(!e.target.closest('header'))toggleMenu(false);if(e.target.tagName==='DIALOG'){let r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}})
document.addEventListener('keydown',e=>{if(e.key==='Escape')toggleMenu(false);if(kit)return;if(e.key==='ArrowRight')setFrame(idx+1);if(e.key==='ArrowLeft')setFrame(idx-1)});
document.addEventListener('touchstart',e=>{begin=e.changedTouches[0].clientX},{passive:true});document.addEventListener('touchend',e=>{if(kit||!e.target.closest('.gallery,#large'))return;let dx=e.changedTouches[0].clientX-begin;if(Math.abs(dx)>40)setFrame(idx-Math.sign(dx))},{passive:true});render()

})();
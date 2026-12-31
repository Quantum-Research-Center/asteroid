const $=s=>document.querySelector(s);
const bookRoot = new URL('.', $('#start-reading')?.href || new URL('../', document.currentScript.src));
// On quantumresearch.center the deploy adds the site's bar, whose breadcrumb takes the place of the toolbar's own title link.
const crumbs=document.querySelector('body>.project-crumbs');
if(crumbs)$('.book-toolbar>a').before(crumbs);
const theme=$('#theme');
function syncTheme(){theme.textContent=document.documentElement.dataset.theme==='dark'?'Light mode':'Dark mode'}
syncTheme();theme.addEventListener('click',()=>{const t=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=t;try{localStorage.setItem('asteroid-theme',t)}catch(e){}syncTheme()});
$('#font').addEventListener('click',()=>{const large=document.body.classList.toggle('large');$('#font').setAttribute('aria-label',large?'Use standard reading text size':'Increase reading text size')});
if ($('#navigation')) {
  // Under the site's bar the drawer opens below the toolbar, wherever the page is scrolled to.
  $('#menu').addEventListener('click',()=>{$('#navigation').style.setProperty('--drawer-top',$('.book-toolbar').getBoundingClientRect().bottom+'px');const open=$('#navigation').classList.toggle('open');$('#menu').setAttribute('aria-expanded',String(open))});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('#navigation').classList.remove('open');$('#menu').setAttribute('aria-expanded','false')}});
  let indexPromise;let queryVersion=0;
  $('#search').addEventListener('input',async e=>{const version=++queryVersion;const q=e.target.value.trim().toLowerCase();const results=$('#search-results');results.replaceChildren();results.hidden=!q;$('#search-status').textContent='';if(!q)return;try{indexPromise??=fetch(new URL('search.json',bookRoot)).then(r=>{if(!r.ok)throw Error();return r.json()});const data=await indexPromise;if(version!==queryVersion)return;const hits=data.filter(c=>(c.title+' '+c.text).toLowerCase().includes(q));$('#search-status').textContent=`${hits.length} matching chapters`;for(const hit of hits){const li=document.createElement('li');const a=document.createElement('a');a.href=new URL(hit.url,bookRoot).href;a.textContent=hit.title;li.append(a);const p=document.createElement('p');const pos=hit.text.toLowerCase().indexOf(q);p.textContent=(pos>40?'…':'')+hit.text.slice(Math.max(0,pos-40),Math.max(0,pos-40)+150)+'…';li.append(p);results.append(li)}}catch(err){indexPromise=null;$('#search-status').textContent='Search could not load. Please try again.'}});
}
const mapToggle=$('#map-toggle');
if(mapToggle){
 const branches=[...document.querySelectorAll('.map-branch')];
 const syncMap=()=>{mapToggle.textContent=branches.some(branch=>branch.open)?'Collapse branches':'Expand branches'};
 mapToggle.hidden=false;
 mapToggle.addEventListener('click',()=>{const open=!branches.some(branch=>branch.open);branches.forEach(branch=>{branch.open=open});syncMap()});
 branches.forEach(branch=>branch.addEventListener('toggle',syncMap));
 syncMap();
}

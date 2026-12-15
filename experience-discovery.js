(()=>{"use strict";
const A=window.UF_ARTISTS||[],R=document.getElementById("experience"),P=document.body.dataset.experience;
if(!R)return;
const $=s=>document.querySelector(s),E=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])),L=a=>"artists/"+a.slug+".html";
const O=A.filter(a=>a.status==="official"),confirmed=O.flatMap(a=>a.catalog.filter(r=>r.tracks?.length).map(r=>({a,r})));
const store={get(k){try{return JSON.parse(localStorage.getItem(k))||[]}catch{return []}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch{}}};
const cover=a=>a.art?'<img loading="lazy" alt="'+E(a.name)+' artwork" src="'+E(a.art)+'">':'<div class="x-placeholder">ARTWORK PENDING</div>';
function machine(){
R.innerHTML='<div class="x-layout"><div class="x-panel"><h2>Tune the frequency</h2><p>Find a released track from a specific artist universe or discover a surprise.</p><label class="x-label" for="soundChoice">Choose the sound</label><select class="x-select" id="soundChoice"><option value="all">All published artists</option>'+O.map(a=>'<option value="'+E(a.slug)+'">'+E(a.name)+' / '+E(a.genre)+'</option>').join("")+'</select><div class="x-actions"><button id="discover" class="x-btn">Discover a track ↗</button></div><p class="x-small">Only release tracks already present in the verified catalogue are selected.</p></div><div id="machineResult" class="x-panel" aria-live="polite"><h2>Awaiting transmission</h2><p class="x-signal">SELECT A FREQUENCY TO BEGIN.</p></div></div>';
let last=-1;
$("#discover").onclick=()=>{const pick=$("#soundChoice").value,pool=confirmed.filter(o=>pick==="all"||o.a.slug===pick).flatMap(o=>o.r.tracks.map(t=>({a:o.a,r:o.r,t})));
if(!pool.length){$("#machineResult").innerHTML='<h2>No verified tracks yet</h2>';return;}
let n=Math.floor(Math.random()*pool.length);if(n===last&&pool.length>1)n=(n+1)%pool.length;last=n;
const o=pool[n],url=o.r.platforms?.[0]?.url||o.a.streaming?.[0]?.url;
$("#machineResult").innerHTML='<div class="x-meta">SIGNAL ACQUIRED</div><h2>'+E(o.t.title)+'</h2><div class="x-grid two"><div>'+cover(o.a)+'</div><div><p><strong>'+E(o.a.name)+'</strong></p><p>'+E(o.r.title)+'</p><p>'+E(o.a.lore)+'</p><div class="x-actions">'+(url?'<a class="x-btn" href="'+E(url)+'" target="_blank" rel="noopener noreferrer">Stream the release ↗</a>':'')+'<a class="x-btn alt" href="'+L(o.a)+'">Explore artist ↗</a></div></div></div><p class="x-small">Full recordings play on the selected external streaming service.</p>';
};
}
function collection(){
let fav=new Set(store.get("uf-records-v1")),q="",favOnly=false;
R.innerHTML='<div class="x-panel"><h2>Digital record collection</h2><p>Flip albums to reveal tracklists. Favourites are saved in this browser only, not in a public account.</p><label for="recordSearch" class="x-label">Search albums or artists</label><input id="recordSearch" class="x-input" type="search" placeholder="Search the catalogue"><div class="x-actions"><button class="x-btn alt" id="showAll">All records</button><button class="x-btn alt" id="showFavorites">My favourites</button></div><p id="recordTotal" class="x-small"></p></div><div class="x-grid" id="recordGrid"></div>';
function draw(){
const items=A.flatMap(a=>a.catalog.map((r,i)=>({a,r,key:a.slug+"-"+i}))).filter(x=>(!favOnly||fav.has(x.key))&&(x.a.name+" "+x.r.title).toLowerCase().includes(q));
$("#recordTotal").textContent=items.length+" records shown · "+fav.size+" favourites stored on this device";
$("#recordGrid").innerHTML=items.map(x=>'<article class="x-card"><button class="x-record" type="button" data-flip="'+E(x.key)+'" aria-label="Flip '+E(x.r.title)+' to view tracklist"><span class="x-record-face front">'+cover(x.a)+'<span class="x-record-overlay">'+E(x.r.title)+'</span></span><span class="x-record-face back"><strong>'+E(x.r.title)+'</strong><p class="x-meta">'+E(x.a.name)+'</p><div class="x-tracklist">'+(x.r.tracks?.length?x.r.tracks.map(t=>'<span class="x-track">'+t.number+'. '+E(t.title)+'</span>').join(""):'Tracklist pending verification')+'</div></span></button><h3>'+E(x.a.name)+'</h3><div class="x-actions"><button class="x-fav" data-fav="'+E(x.key)+'" aria-pressed="'+fav.has(x.key)+'">'+(fav.has(x.key)?"♥ Saved":"♡ Save")+'</button><a class="x-btn alt" href="'+L(x.a)+'">Artist ↗</a></div></article>').join("")||'<p>No records match your selection.</p>';
document.querySelectorAll("[data-flip]").forEach(b=>b.onclick=()=>{b.classList.toggle("flipped");b.setAttribute("aria-label",b.classList.contains("flipped")?"View cover":"View tracklist")});
document.querySelectorAll("[data-fav]").forEach(b=>b.onclick=()=>{fav.has(b.dataset.fav)?fav.delete(b.dataset.fav):fav.add(b.dataset.fav);store.set("uf-records-v1",[...fav]);draw()});
}
$("#recordSearch").oninput=e=>{q=e.target.value.trim().toLowerCase();draw()};
$("#showAll").onclick=()=>{favOnly=false;draw()};$("#showFavorites").onclick=()=>{favOnly=true;draw()};draw();
}
function transmissions(){
let found=new Set(store.get("uf-transmissions-v1"));
const clues={
"the-blackwood-institute":["What is the numbered investigation unit?","UNIT7"],
"the-unclaimed-show":["Name of the nightmare carnival?","HOLLOWGRIN"],
"sons-of-ragnarok":["Name of the Norse end-times?","RAGNAROK"],
"when-the-demons-call":["Which named character begins with G?","GRIMM"],
"saint-monroe":["What is Saint's surname?","MONROE"],
"necrostatic":["What did Mortessa become?","DELIRIA"],
"punjab-di-garj":["Which drum anchors this band's fusion?","DHOL"],
"the-gallows-saints":["Which word comes before Saints in the band name?","GALLOWS"]
};
const normalize=v=>v.toUpperCase().normalize("NFD").replace(/[\u0300-\u036f\s_-]/g,"");
R.innerHTML='<div class="x-panel"><h2>Signal decryption</h2><p>Eight separate transmissions. Solve each question using the established artist lore. These are fictional puzzles, not new canon.</p><p id="decoded" class="x-statusline"></p><button id="reset" class="x-btn alt">Reset discoveries</button></div><div class="x-grid two" id="signals"></div>';
function draw(){
$("#decoded").textContent=found.size+" / "+A.length+" decoded on this device";
$("#signals").innerHTML=A.map((artist,i)=>{
const clue=clues[artist.slug]||["What is this artist's name?",artist.name],done=found.has(artist.slug);
return '<article class="x-card"><p class="x-meta">UF SIGNAL '+String(i+1).padStart(2,"0")+'</p><h3>'+E(artist.name)+'</h3><p>'+E(clue[0])+'</p>'+(done?'<div class="x-archive-reveal"><strong>'+E(artist.identity)+'</strong><p>'+E(artist.lore)+'</p><a href="'+L(artist)+'">Open artist archive ↗</a></div>':'<label class="x-label" for="code-'+E(artist.slug)+'">Decode phrase</label><input class="x-input" id="code-'+E(artist.slug)+'" autocomplete="off" placeholder="Enter a lore keyword"><button class="x-btn alt" style="margin-top:10px" data-unlock="'+E(artist.slug)+'">Unlock transmission ↗</button><p role="status" class="x-small" id="status-'+E(artist.slug)+'"></p>')+'</article>';
}).join("");
document.querySelectorAll("[data-unlock]").forEach(btn=>btn.onclick=()=>{
const slug=btn.dataset.unlock,value=$("#code-"+slug).value.trim(),answer=clues[slug]?.[1]||"";
if(normalize(value)===normalize(answer)){found.add(slug);store.set("uf-transmissions-v1",[...found]);draw()}else $("#status-"+slug).textContent="Signal not recognised. Try another lore keyword.";
});
}
$("#reset").onclick=()=>{found.clear();store.set("uf-transmissions-v1",[]);draw()};draw();
}
({machine,collection,transmissions}[P]||machine)();
})();
/* UNBOUND FREQUENCY / Unified listening experience
   No self-hosted audio or third-party embeds: release pages open in new tabs.
   HyperFollow and catalogue links are curated and verified before publication. */
(()=>{
"use strict";
if(document.body.dataset.page!=="radio")return;
const root=document.getElementById("content");
const artists=(window.UF_ARTISTS||[]).filter(a=>a.status==="official");
const curated=window.UF_DISTROKID_STATIONS||[];
if(!root||artists.length===0)return;
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl=v=>{try{const u=new URL(v);return u.protocol==="https:"?u.href:null}catch{return null}};
const releaseEntries=artists.flatMap(a=>(a.catalog||[]).map(r=>({a,r,station:curated.find(x=>x.artist===a.slug&&x.title.toLowerCase()===r.title.toLowerCase())||null})));
const requestedArtist=new URLSearchParams(location.search).get("artist");
let active=artists.some(a=>a.slug===requestedArtist)?requestedArtist:"all",query="";
const section=document.createElement("section");
section.className="uf-section uf-listening-section";section.id="distrokid-stations";
section.innerHTML='<div class="uf-wrap"><div class="uf-radio-intro"><div><span class="uf-kicker">Radio frequencies / Streaming hub</span><h2>THE LISTENING STATIONS</h2><p>One place for every published Unbound Frequency artist. Discover release pages, preview tracks where DistroKid offers them, and choose your preferred streaming service. Music plays on the provider’s website.</p></div><canvas id="uf-spectrum" width="640" height="128" aria-label="Decorative audio-frequency animation"></canvas></div><div class="uf-card uf-listening-controls"><div class="uf-field"><label for="uf-search-releases">Find a release</label><input id="uf-search-releases" type="search" placeholder="Search release or artist…" autocomplete="off"></div><div><div class="uf-radio-filter-label" id="uf-filter-label">Filter by artist</div><div id="uf-artist-filters" class="uf-filter" role="group" aria-labelledby="uf-filter-label"></div></div></div><p id="uf-result-count" class="uf-note" aria-live="polite"></p><div id="uf-release-grid" class="uf-grid two"></div><p class="uf-note uf-radio-note">HyperFollow is hosted by DistroKid. Artist artwork is used where the exact album cover has not been supplied. Streaming links vary by territory and subscription. No full-length recordings are stored on this website.</p></div>';
root.append(section);
const filter=section.querySelector("#uf-artist-filters");
const listing=section.querySelector("#uf-release-grid");
const counter=section.querySelector("#uf-result-count");
const search=section.querySelector("#uf-search-releases");
function getLinks(item){
 const {a,r,station}=item,links=[];
 const hf=station?.url||(r.platforms||[]).find(p=>p.platform==="DistroKid HyperFollow")?.url;
 if(safeUrl(hf))links.push({url:hf,label:"Open DistroKid station",primary:true});
 for(const p of r.platforms||[]){if(p.platform==="DistroKid HyperFollow")continue;if(safeUrl(p.url)&&!links.some(x=>x.url===p.url))links.push({url:p.url,label:"Listen on "+p.platform})}
 if(!links.length)for(const p of a.streaming||[]){if(safeUrl(p.url)&&!links.some(x=>x.url===p.url))links.push({url:p.url,label:"Explore "+p.platform+" catalogue"})}
 return links;
}
function card(item){
 const {a,r,station}=item,links=getLinks(item);
 const cover=a.art?'<img loading="lazy" src="'+esc(a.art)+'" alt="'+esc(a.name)+' artist artwork; release-specific cover not verified"><span class="uf-art-caption">Artist artwork · not release-specific cover</span>':'<div class="uf-art-pending" role="img" aria-label="Artist artwork awaiting verification"><strong>'+esc(a.name)+'</strong><span>Artwork pending verification</span></div>';
 const verifiedTracks=Array.isArray(r.tracks)&&r.tracks.length>0;
 const verifiedStation=Boolean(station||(r.platforms||[]).some(p=>p.platform==="DistroKid HyperFollow"));
 const canListen=verifiedStation||verifiedTracks||String(r.status||"").includes("published");
 const phase=!canListen?"Catalogue entry — verification pending":verifiedStation?"Verified DistroKid station":"Streaming catalogue";
 const meta=verifiedTracks?r.tracks.length+" named tracks":Number.isInteger(r.storefrontTrackCount)?r.storefrontTrackCount+" tracks listed at storefront · titles pending":String(r.status||"").includes("tracklist pending")?"Tracklist not yet verified":"Tracklist awaiting verification";
 const date=r.date?new Date(r.date+"T12:00:00Z").toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"}):"Release date not confirmed";
 const actions=links.map((link,i)=>'<a class="uf-action'+(i?' alt':'')+'" href="'+esc(link.url)+'" rel="noopener noreferrer" target="_blank">'+esc(link.label)+' ↗</a>').join("");
 return '<article class="uf-card uf-release-card"><div class="uf-release-cover">'+cover+'</div><div class="uf-release-body"><div class="uf-kicker">'+esc(a.name)+'</div><h3>'+esc(r.title)+'</h3><div class="uf-release-facts"><span>'+esc(phase)+'</span><span>'+esc(meta)+'</span><span>'+esc(date)+'</span></div><div class="uf-actions">'+actions+'<a class="uf-action alt" href="artists/'+esc(a.slug)+'.html">Artist profile ↗</a></div></div></article>';
}
function render(){
 const filtered=releaseEntries.filter(({a,r})=>(active==="all"||active===a.slug)&&(a.name+" "+r.title+" "+(r.status||"")).toLowerCase().includes(query));
 filter.innerHTML=['all',...artists.map(a=>a.slug)].map(slug=>{
 const artist=artists.find(a=>a.slug===slug);
 const name=artist?artist.name:"All releases";
 return '<button type="button" data-artist="'+esc(slug)+'" aria-pressed="'+(active===slug)+'">'+esc(name)+'</button>';
 }).join("");
 filter.querySelectorAll("button").forEach(button=>button.onclick=()=>{active=button.dataset.artist;render()});
 counter.textContent=filtered.length+" release"+(filtered.length===1?"":"s")+" shown · "+artists.length+" released artists";
 listing.innerHTML=filtered.length?filtered.map(card).join(""):'<div class="uf-status">No releases match this search. Try another title or artist.</div>';
}
search.addEventListener("input",e=>{query=e.target.value.trim().toLowerCase();render()});
render();
const canvas=section.querySelector("#uf-spectrum"),ctx=canvas.getContext("2d");
if(!ctx)return;
const reduced=window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
let t=0;
function wave(){
 ctx.clearRect(0,0,canvas.width,canvas.height);ctx.fillStyle="#100a16";ctx.fillRect(0,0,canvas.width,canvas.height);
 const count=48,gap=5,bar=(canvas.width-(count+1)*gap)/count;
 for(let i=0;i<count;i++){
  const amp=.14+.42*Math.abs(Math.sin(i*.32+t))+.12*Math.abs(Math.cos(i*.5+t*.4));
  const h=Math.max(4,amp*canvas.height),x=gap+i*(bar+gap);
  ctx.globalAlpha=.5+.4*amp;ctx.fillStyle=i%6===0?"#e5b8f2":"#a45ac4";ctx.fillRect(x,(canvas.height-h)/2,bar,h);
 }
 ctx.globalAlpha=1;
 if(!reduced){t+=.023;requestAnimationFrame(wave)}
}
wave();
})();

/* Unbound Frequency Radio — streaming-platform discovery, not audio hosting. */
(()=>{
 "use strict";
 if(document.body.dataset.page!=="radio")return;
 const root=document.getElementById("content"),artists=(window.UF_ARTISTS||[]).filter(a=>a.status==="official");
 if(!root||!artists.length)return;
 const esc=s=>String(s||"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const section=document.createElement("section");
 section.className="uf-section";
 section.innerHTML='<div class="uf-wrap"><h2>Select an artist frequency</h2><div class="uf-card"><label for="radioArtist">Artist channel</label><select id="radioArtist" style="display:block;width:100%;max-width:430px;margin:10px 0 15px;padding:12px;background:#130e19;color:white;border:1px solid #71517e">'+artists.map(a=>'<option value="'+esc(a.slug)+'">'+esc(a.name)+'</option>').join("")+'</select><canvas id="radioSpectrum" width="920" height="168" aria-label="Decorative frequency waveform" style="display:block;width:100%;height:168px;background:#0c0811;border:1px solid #5e3b72"></canvas><div class="uf-actions" style="margin-top:16px"><a class="uf-action" id="radioStream" target="_blank" rel="noopener noreferrer">Listen on streaming platform ↗</a><a class="uf-action alt" id="radioProfile">Artist profile ↗</a></div><p class="uf-note" id="radioMessage" role="status" aria-live="polite">Full-length recordings play on the artist’s official streaming platform. The visualiser is decorative and does not analyse third-party audio.</p></div></div>';
 root.append(section);

 const hStations=(window.UF_DISTROKID_STATIONS||[]).filter(x=>artists.some(a=>a.slug===x.artist)&&/^https:\/\/distrokid\.com\/hyperfollow\//.test(x.url));
 const stationList=document.createElement("section");
 stationList.className="uf-section";
 stationList.id="distrokid-stations";
 stationList.innerHTML='<div class="uf-wrap"><h2>DistroKid HyperFollow Listening Stations</h2><p>Open a verified DistroKid release page to hear any available audio previews and choose Spotify, Apple Music, Amazon Music or other linked platforms for the full recordings. Playback takes place on DistroKid or your chosen service, not inside this site.</p><div id="dkArtistFilter" class="uf-actions" style="flex-wrap:wrap;margin:16px 0"></div><div id="dkReleaseCards" class="uf-grid two"></div><p class="uf-note">Additional DistroKid pages will be listed once their exact release URLs are verified. Links to the other released artists remain available through Unbound Radio above.</p></div>';
 root.append(stationList);
 const filter=stationList.querySelector("#dkArtistFilter"),cards=stationList.querySelector("#dkReleaseCards");
 let active="all";
 function drawStations(){
   filter.innerHTML=['all',...new Set(hStations.map(x=>x.artist))].map(id=>{const a=artists.find(x=>x.slug===id);return '<button type="button" class="uf-action '+(active===id?'':'alt')+'" data-artist="'+esc(id)+'" aria-pressed="'+(active===id)+'">'+(a?esc(a.name):'All DistroKid releases')+'</button>'}).join('');
   filter.querySelectorAll("[data-artist]").forEach(b=>b.onclick=()=>{active=b.dataset.artist;drawStations()});
   const entries=hStations.filter(x=>active==='all'||x.artist===active);
   cards.innerHTML=entries.length?entries.map(x=>{
     const a=artists.find(z=>z.slug===x.artist);
     return '<article class="uf-card">'+(a.art?'<img src="'+esc(a.art)+'" alt="'+esc(a.name)+' artist artwork" loading="lazy">':'<div class="uf-banner">ARTWORK PENDING</div>')+'<div class="uf-status">DistroKid / HyperFollow</div><h3>'+esc(x.title)+'</h3><p>'+esc(a.name)+'</p><p class="uf-note">'+(x.audioPreview?'Audio preview shown on DistroKid page':'Streaming-service links available on the DistroKid page')+'</p><a class="uf-action" href="'+esc(x.url)+'" target="_blank" rel="noopener noreferrer">Open listening station ↗</a></article>';
   }).join(''):'<p>No verified DistroKid release pages available for this selection.</p>';
 }
 drawStations();

 const select=document.getElementById("radioArtist"),listen=document.getElementById("radioStream"),profile=document.getElementById("radioProfile"),message=document.getElementById("radioMessage"),canvas=document.getElementById("radioSpectrum"),ctx=canvas.getContext("2d");
 const reduce=window.matchMedia&&window.matchMedia("(prefers-reduced-motion: reduce)").matches;
 let frame=null,t=0;
 function choose(){
   const artist=artists.find(a=>a.slug===select.value)||artists[0];
   profile.href="artists/"+artist.slug+".html";
   const chosen=hStations.find(x=>x.artist===artist.slug);
   const destination=chosen?{url:chosen.url,platform:"DistroKid HyperFollow"}:(artist.streaming||[]).find(x=>/^https:\/\//.test(x.url));
   if(destination){listen.href=destination.url;listen.hidden=false;listen.textContent="Listen on "+destination.platform+" ↗";message.textContent="Open "+destination.platform+" to hear full recordings by "+artist.name+". The visualiser here is decorative."}
   else{listen.hidden=true;listen.removeAttribute("href");message.textContent="A verified streaming link for "+artist.name+" has not been added yet. Explore the artist profile for updates."}
 }
 function draw(){
   const w=canvas.width,h=canvas.height,bars=66;
   ctx.fillStyle="#0c0811";ctx.fillRect(0,0,w,h);
   for(let i=0;i<bars;i++){
     const wave=.14+.29*Math.abs(Math.sin(i*.36+t))+.18*Math.abs(Math.cos(i*.17-t*.7));
     const height=Math.max(4,wave*(h-20)),gap=4,bw=(w-gap*(bars+1))/bars,x=gap+i*(bw+gap),y=(h-height)/2;
     ctx.fillStyle=i%5===0?"#ebbdff":"#a24bc9";ctx.globalAlpha=.35+.4*wave;ctx.fillRect(x,y,bw,height);
   }
   ctx.globalAlpha=1;t+=.022;
   if(!reduce)frame=requestAnimationFrame(draw);
 }
 select.addEventListener("change",choose);choose();draw();
})();

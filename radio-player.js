/* Unbound Frequency radio, self-hosted authorised previews only. */
(()=>{
 if(document.body.dataset.page!=="radio")return;
 const root=document.getElementById("content");if(!root||!window.UF_ARTISTS)return;
 const artists=window.UF_ARTISTS.filter(a=>a.status==="official");
 const html='<section class="uf-section"><div class="uf-wrap"><h2>Live preview spectrum</h2><div class="uf-card"><label for="radioArtist">Artist channel</label><select id="radioArtist" style="display:block;width:100%;max-width:430px;margin:10px 0 15px;padding:12px;background:#130e19;color:white;border:1px solid #71517e">'+artists.map(a=>'<option value="'+a.slug+'">'+a.name+'</option>').join('')+'</select><canvas id="radioSpectrum" width="920" height="168" aria-label="Music frequency visualiser" style="display:block;width:100%;height:168px;background:#0c0811;border:1px solid #5e3b72"></canvas><div class="uf-actions" style="margin-top:16px"><button type="button" class="uf-action" id="radioPlay">Play authorised preview</button><a class="uf-action alt" id="radioArtistLink" href="artists/'+artists[0].slug+'.html">Artist profile ↗</a></div><p class="uf-note" id="radioMessage" role="status" aria-live="polite">No audio has been uploaded yet. To enable a channel, add a properly licensed preview file at audio/artist-slug.mp3. The waveform is silent until playback.</p></div></div></section>';
 root.insertAdjacentHTML("beforeend",html);
 const select=document.getElementById("radioArtist"),button=document.getElementById("radioPlay"),message=document.getElementById("radioMessage"),link=document.getElementById("radioArtistLink"),canvas=document.getElementById("radioSpectrum"),ctx=canvas.getContext("2d");
 let audio=null,actx=null,analyser=null,frame=null,data=null;
 function draw(){
   const w=canvas.width,h=canvas.height;
   ctx.clearRect(0,0,w,h);ctx.fillStyle="#110a18";ctx.fillRect(0,0,w,h);
   const bands=72,pad=5,bw=(w-(bands+1)*pad)/bands;
   if(analyser&&audio&&!audio.paused){
      if(!data)data=new Uint8Array(analyser.frequencyBinCount);
      analyser.getByteFrequencyData(data);
      for(let i=0;i<bands;i++){const v=data[Math.floor((i/bands)*Math.min(data.length-1,360))]/255;const bh=Math.max(3,v*(h-30));ctx.fillStyle=i%4===0?"#f2c4ff":"#a34cd5";ctx.fillRect(pad+i*(bw+pad),(h-bh)/2,bw,bh)}
   } else {ctx.strokeStyle="#8b42b4";ctx.beginPath();ctx.moveTo(0,h/2);ctx.lineTo(w,h/2);ctx.stroke()}
   if(analyser&&audio&&!audio.paused)frame=requestAnimationFrame(draw);
 }
 function stop(){if(frame){cancelAnimationFrame(frame);frame=null}if(audio){audio.pause();audio.src=""}if(actx){actx.close().catch(()=>{})}audio=null;actx=null;analyser=null;data=null;button.textContent="Play authorised preview";draw()}
 select.addEventListener("change",()=>{stop();link.href="artists/"+select.value+".html";message.textContent="Channel selected. Playback requires an authorised audio preview in the site's audio folder."});
 button.addEventListener("click",async()=>{
   if(audio&&!audio.paused){audio.pause();button.textContent="Resume preview";draw();return}
   try{
     if(!audio){
       audio=new Audio("audio/"+select.value+".mp3");audio.preload="none";
       actx=new (window.AudioContext||window.webkitAudioContext)();
       analyser=actx.createAnalyser();analyser.fftSize=1024;
       const src=actx.createMediaElementSource(audio);src.connect(analyser);analyser.connect(actx.destination);
       audio.onended=()=>{button.textContent="Replay preview";draw()};
     }
     await actx.resume();await audio.play();
     button.textContent="Pause preview";message.textContent="Playing the authorised preview. Spectrum reacts to this audio.";
     if(!frame)draw();
   }catch(e){stop();message.textContent="Preview unavailable. No authorised audio file is installed for this channel yet; use the artist's official streaming link instead."}
 });
 draw();
})();

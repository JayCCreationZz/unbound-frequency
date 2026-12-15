(()=>{"use strict";
const A=window.UF_ARTISTS||[],root=document.getElementById("experience");if(!root||document.body.dataset.experience!=="promo")return;
const $=s=>document.querySelector(s);
root.innerHTML='<div class="x-layout"><div class="x-panel"><h2>Promotional studio</h2><p>Generate branded social graphics using the label’s existing artist artwork. Nothing is uploaded to a server.</p><label class="x-label" for="promoArtist">Choose artist</label><select class="x-select" id="promoArtist">'+A.map(a=>'<option value="'+a.slug+'">'+a.name+'</option>').join("")+'</select><label class="x-label" for="promoSize">Image format</label><select class="x-select" id="promoSize"><option value="square">Square — 1080 × 1080</option><option value="story">Story — 1080 × 1920</option><option value="wide">Landscape — 1200 × 630</option></select><label class="x-label" for="promoHeadline">Headline</label><input class="x-input" id="promoHeadline" maxlength="90" value="DISCOVER THE FREQUENCY"><label class="x-label" for="promoLine">Supporting text</label><input class="x-input" id="promoLine" maxlength="110" value="ONE LABEL. NO CREATIVE BOUNDARIES."><div class="x-actions"><button class="x-btn" id="promoExport" type="button">Download PNG ↓</button><button class="x-btn alt" id="promoCopy" type="button">Copy caption</button></div><p id="promoStatus" class="x-statusline" role="status"></p><p class="x-small">Use only confirmed release claims. This tool does not add unverified dates, prices or artwork.</p></div><div class="x-panel"><h2>Social preview</h2><canvas id="promoCanvas" class="x-preview-canvas" width="1080" height="1080" aria-label="Generated promotional graphic"></canvas></div></div>';
const c=$("#promoCanvas"),ctx=c.getContext("2d"),img=new Image();let current=0;
const artist=()=>A.find(a=>a.slug===$("#promoArtist").value)||A[0];
function lines(text,width,size,max){ctx.font="900 "+size+"px Impact,Arial,sans-serif";let out=[],line="";for(const word of text.trim().split(/\s+/)){const candidate=line?line+" "+word:word;if(ctx.measureText(candidate).width>width&&line){out.push(line);line=word}else line=candidate}if(line)out.push(line);return out.slice(0,max)}
function render(){
const format=$("#promoSize").value,w=format==="wide"?1200:1080,h=format==="story"?1920:format==="wide"?630:1080;c.width=w;c.height=h;
const grd=ctx.createLinearGradient(0,0,w,h);grd.addColorStop(0,"#0a0712");grd.addColorStop(1,"#3a174b");ctx.fillStyle=grd;ctx.fillRect(0,0,w,h);
if(img.complete&&img.naturalWidth){const scale=Math.max(w/img.width,h/img.height),iw=img.width*scale,ih=img.height*scale;ctx.globalAlpha=.75;ctx.drawImage(img,(w-iw)/2,(h-ih)/2,iw,ih);ctx.globalAlpha=1}
const overlay=ctx.createLinearGradient(0,0,0,h);overlay.addColorStop(0,"#0b0610cc");overlay.addColorStop(.32,"#07030a25");overlay.addColorStop(.55,"#07030b77");overlay.addColorStop(1,"#07030af5");ctx.fillStyle=overlay;ctx.fillRect(0,0,w,h);
ctx.lineWidth=7;ctx.strokeStyle="#c083dc";ctx.strokeRect(25,25,w-50,h-50);
ctx.fillStyle="#e9c9f4";ctx.font="bold 33px Arial,sans-serif";ctx.fillText("UF / UNBOUND FREQUENCY",65,99);
const title=($("#promoHeadline").value||artist().name).toUpperCase(),fontSize=format==="wide"?67:90,headLines=lines(title,w-140,fontSize,4);
const start=h-(format==="story"?630:format==="wide"?290:375);
ctx.fillStyle="#fff";headLines.forEach((text,i)=>{ctx.font="900 "+fontSize+"px Impact,Arial,sans-serif";ctx.fillText(text,65,start+i*(fontSize+13))});
ctx.fillStyle="#e9b9fa";ctx.font="bold "+(format==="wide"?27:33)+"px Arial,sans-serif";ctx.fillText(artist().name.toUpperCase(),65,h-175);
ctx.fillStyle="#dfc5e9";ctx.font=(format==="wide"?23:27)+"px Arial,sans-serif";
const sub=lines(($("#promoLine").value||"").toUpperCase(),w-130,format==="wide"?23:27,2);
sub.forEach((x,i)=>ctx.fillText(x,65,h-125+i*33));
ctx.strokeStyle="#b973d4";ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(65,h-60);ctx.lineTo(w-65,h-60);ctx.stroke();
}
function load(){const index=++current;img.onload=()=>{if(index===current)render()};img.onerror=()=>{if(index===current)render()};const a=artist();if(a.art)img.src=a.art;else{img.removeAttribute("src");render()}}
$("#promoArtist").onchange=load;$("#promoSize").onchange=render;$("#promoHeadline").oninput=render;$("#promoLine").oninput=render;
$("#promoExport").onclick=()=>{try{c.toBlob(blob=>{if(!blob){$("#promoStatus").textContent="Image export was not available.";return}const u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download="unbound-"+artist().slug+"-"+$("#promoSize").value+".png";a.click();setTimeout(()=>URL.revokeObjectURL(u),10000);$("#promoStatus").textContent="PNG exported successfully."},"image/png")}catch(e){$("#promoStatus").textContent="Browser could not export this preview."}};
$("#promoCopy").onclick=async()=>{const msg=$("#promoHeadline").value+"\n"+artist().name+"\n"+$("#promoLine").value+"\nhttps://jayccreationzz.github.io/unbound-frequency/artists/"+artist().slug+".html";try{await navigator.clipboard.writeText(msg);$("#promoStatus").textContent="Caption copied."}catch(e){$("#promoStatus").textContent="Clipboard unavailable in this browser."}};
load();
})();
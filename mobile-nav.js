/* UF mobile navigation enhancement for shared artist/feature headers.
   Homepage retains its existing tested menu implementation. */
(()=>{
"use strict";
document.querySelectorAll("header.uf-top").forEach((header,index)=>{
 const nav=header.querySelector("nav");if(!nav||header.querySelector(".uf-nav-toggle"))return;
 const id=nav.id||"uf-mobile-nav-"+(index+1);nav.id=id;
 const button=document.createElement("button");
 button.type="button";button.className="uf-nav-toggle";button.setAttribute("aria-controls",id);
 button.setAttribute("aria-expanded","false");button.setAttribute("aria-label","Open site menu");
 button.textContent="☰ Menu";
 const wrapper=header.querySelector(".uf-wrap")||header;wrapper.insertBefore(button,nav);
 header.classList.add("uf-nav-enhanced");
 function toggle(open){
  header.classList.toggle("uf-nav-open",open);
  button.setAttribute("aria-expanded",String(open));
  button.setAttribute("aria-label",open?"Close site menu":"Open site menu");
  button.textContent=open?"✕ Close":"☰ Menu";
 }
 button.addEventListener("click",()=>toggle(!header.classList.contains("uf-nav-open")));
 nav.querySelectorAll("a").forEach(a=>a.addEventListener("click",()=>toggle(false)));
 document.addEventListener("keydown",e=>{if(e.key==="Escape"&&header.classList.contains("uf-nav-open")){toggle(false);button.focus()}});
 document.addEventListener("click",e=>{if(!header.contains(e.target))toggle(false)});
 window.matchMedia?.("(min-width: 991px)")?.addEventListener?.("change",e=>{if(e.matches)toggle(false)});
});
})();
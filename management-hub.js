/* UF private operations; only a publishable Supabase key may be used here. */
(async function(){
"use strict";
const $=q=>document.querySelector(q),$$=q=>[...document.querySelectorAll(q)];
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const settings={url:String(window.UF_SUPABASE_URL||"").trim(),key:String(window.UF_SUPABASE_PUBLISHABLE_KEY||"").trim()};
const T={artists:"uf_managed_artists",releases:"uf_managed_releases",applications:"uf_artist_applications",tasks:"uf_management_tasks",masters:"uf_master_tracks",audit:"uf_management_audit"};
const write={artists:["owner","editor"],releases:["owner","editor"],applications:["owner","editor","reviewer"],tasks:["owner","editor","reviewer"],masters:["owner","editor"]};
const labels={artists:"Artists",releases:"Releases",applications:"Applications",tasks:"Tasks",masters:"Track Vault",audit:"Audit"};
let db={artists:[],releases:[],applications:[],tasks:[],masters:[],audit:[]},client=null,me=null,role=null,tab="overview";
function show(id){["mh-setup","mh-login","mh-denied","mh-app"].forEach(i=>$("#"+i).hidden=i!==id)}
function alert(message,type="success"){const e=$("#mh-flash");e.textContent=message;e.dataset.type=type;e.hidden=false}
function err(e){return e?.message||String(e)}
function allow(k){return write[k]?.includes(role)||false}
function opt(v,title,selected){return '<option value="'+esc(v)+'"'+(v===selected?" selected":"")+'>'+esc(title)+'</option>'}
function isUrl(v){try{return ["http:","https:"].includes(new URL(v).protocol)}catch{return false}}
function name(id){return db.artists.find(x=>x.id===id)?.name||"Unlinked"}
function when(v){return v?new Date(v).toLocaleDateString("en-GB"):"—"}
function textLink(label,value){return isUrl(value)?'<a href="'+esc(value)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+' ↗</a>':"—"}
async function load(){
const keys=["artists","releases","applications","tasks","masters",...(role==="owner"?["audit"]:[])];
for(const k of keys){const col=k==="audit"?"at":"created_at";const r=await client.from(T[k]).select("*").order(col,{ascending:false}).limit(400);if(r.error)throw new Error(k+": "+r.error.message);db[k]=r.data||[]}
draw();
}
function summary(){
const stats=[["Artists",db.artists.length],["Releases",db.releases.length],["Applications",db.applications.length],["Private tracks",db.masters.length]];
return '<div class="mh-metrics">'+stats.map(x=>'<div class="mh-metric"><strong>'+x[1]+'</strong><span>'+x[0]+'</span></div>').join("")+'</div><div class="mh-grid"><section class="mh-card"><h2>Applicant reviews</h2><p>'+db.applications.filter(x=>["received","listening","shortlisted"].includes(x.status)).length+' awaiting a decision</p><button class="mh-button alt" data-go="applications">Review applications ↗</button></section><section class="mh-card"><h2>Operations queue</h2><p>'+db.tasks.filter(x=>x.status!=="done").length+' active tasks</p><button class="mh-button alt" data-go="tasks">Open tasks ↗</button></section><section class="mh-card"><h2>Release office</h2><p>Manage private planning stages without publishing unfinished work to your public website.</p><button class="mh-button alt" data-go="releases">Release planner ↗</button></section><section class="mh-card"><h2>Access level</h2><p>Signed in using Supabase Authentication and role-based database permissions.</p><p class="mh-small">'+esc(role)+'</p></section></div>';
}
function list(k,cols,fn){
return '<div class="mh-table-wrap"><table class="mh-table"><thead><tr>'+cols.map(x=>'<th>'+x+'</th>').join("")+'<th>Actions</th></tr></thead><tbody>'+
(db[k].length?db[k].map(x=>'<tr>'+fn(x).map(c=>'<td>'+c+'</td>').join("")+'<td>'+(allow(k)?'<button class="mh-button alt" data-edit="'+k+":"+esc(x.id)+'">Edit</button>':"")+(role==="owner"?'<button class="mh-button danger" data-del="'+k+":"+esc(x.id)+'">Delete</button>':"")+'</td></tr>').join(""):'<tr><td colspan="'+(cols.length+1)+'" class="mh-empty">No private records have been added.</td></tr>')+'</tbody></table></div>';
}
function section(k,description,table){
return '<div class="mh-toolbar"><h2>'+labels[k]+'</h2>'+(allow(k)?'<button class="mh-button" data-add="'+k+'">+ Add '+k.slice(0,-1)+'</button>':"")+'</div><p class="mh-small">'+description+'</p>'+table;
}
function draw(){
$$("[data-tab]").forEach(b=>b.setAttribute("aria-selected",String(b.dataset.tab===tab)));
const target=$("#mh-content");
if(tab==="overview")target.innerHTML=summary();
if(tab==="artists")target.innerHTML=section(tab,"Internal roster. You may import the public eight-artist list without importing confidential data.",(allow("artists")?'<p><button class="mh-button alt" id="mh-import">Import eight public artists</button></p>':"")+list(tab,["Artist","Genre","Stage","Modified"],a=>['<strong>'+esc(a.name)+'</strong><p>'+esc(a.slug)+'</p>',esc(a.genre),esc(a.status),when(a.updated_at)]));
if(tab==="releases")target.innerHTML=section(tab,"Release planning is private. Public pages are not changed automatically.",list(tab,["Release","Artist","Stage","Date"],x=>['<strong>'+esc(x.title)+'</strong>',esc(name(x.artist_id)),esc(x.status),when(x.planned_date)]));
if(tab==="applications")target.innerHTML=section(tab,"Formspree handles incoming website submissions. Review those in Formspree, then enter selected records here manually. No secret API key is exposed.",'<p><a href="https://formspree.io/" rel="noopener noreferrer" target="_blank" class="mh-button alt">Formspree inbox ↗</a></p>'+list(tab,["Artist","Email","Stage","Received"],x=>[esc(x.artist_name),esc(x.contact_email),esc(x.status),when(x.created_at)]));
if(tab==="tasks")target.innerHTML=section(tab,"Private actions, deadlines and priorities for staff.",list(tab,["Task","Priority","Stage","Due"],x=>['<strong>'+esc(x.title)+'</strong><p>'+esc(x.description||"").slice(0,140)+'</p>',esc(x.priority),esc(x.status),when(x.due_date)]));
if(tab==="masters")target.innerHTML='<div class="mh-toolbar"><h2>Private Track Vault</h2></div><p class="mh-small">Tracks uploaded from Unbound Frequency HQ for Windows. Files remain in private Supabase Storage. Signed listening URLs expire after two minutes; approval is internal and does not release music to DistroKid.</p><p class="mh-small">'+db.masters.length+' private recordings</p>'+
 '<div class="mh-table-wrap"><table class="mh-table"><thead><tr><th>Artist</th><th>Track</th><th>Format / MB</th><th>Approval</th><th>Actions</th></tr></thead><tbody>'+
 (db.masters.length?db.masters.map(t=>'<tr><td>'+esc(name(t.artist_id))+'</td><td><strong>'+esc(t.title)+'</strong><br><span class="mh-note">'+esc(t.original_filename)+'</span></td><td>'+esc(t.mime_type)+' / '+Math.round(t.file_size/1048576*10)/10+'</td><td>'+esc(t.approval)+'</td><td><button class="mh-button alt" data-preview="'+esc(t.id)+'">Preview privately ↗</button> '+(allow("masters")?'<select aria-label="Set approval for '+esc(t.title)+'" data-approval="'+esc(t.id)+'">'+["draft","review","approved","rejected"].map(x=>opt(x,x,t.approval)).join("")+'</select><button class="mh-button alt" data-save-approval="'+esc(t.id)+'">Save</button>':"")+'</td></tr>').join(""):'<tr><td colspan="5" class="mh-empty">No masters uploaded. Use the Windows HQ executable to add your first track.</td></tr>')+'</tbody></table></div>';

if(tab==="audit")target.innerHTML='<h2>Audit activity</h2><p class="mh-small">Owner-only change metadata. No application messages or private notes are copied to this log.</p>'+ (role==="owner"?'<div class="mh-table-wrap"><table class="mh-table"><thead><tr><th>Time</th><th>Action</th><th>Table</th><th>Actor</th></tr></thead><tbody>'+db.audit.map(x=>'<tr><td>'+when(x.at)+'</td><td>'+esc(x.action)+'</td><td>'+esc(x.entity_table)+'</td><td>'+esc(x.actor_id)+'</td></tr>').join("")+'</tbody></table></div>':"Owner access required.");
target.querySelectorAll("[data-go]").forEach(b=>b.onclick=()=>{tab=b.dataset.go;draw()});
target.querySelectorAll("[data-add]").forEach(b=>b.onclick=()=>editor(b.dataset.add));
target.querySelectorAll("[data-edit]").forEach(b=>b.onclick=()=>{const [k,id]=b.dataset.edit.split(":");editor(k,id)});
target.querySelectorAll("[data-del]").forEach(b=>b.onclick=()=>{const [k,id]=b.dataset.del.split(":");erase(k,id)});
target.querySelectorAll("[data-preview]").forEach(b=>b.onclick=async()=>{
 const row=db.masters.find(t=>t.id===b.dataset.preview);
 if(!row)return;
 b.disabled=true;
 try{const {data,error}=await client.storage.from("uf-private-masters").createSignedUrl(row.storage_path,120);
 if(error)throw error;
 window.open(data.signedUrl,"_blank","noopener,noreferrer");
 }catch(e){alert("Private preview failed: "+err(e),"error")}
 finally{b.disabled=false}
});
target.querySelectorAll("[data-save-approval]").forEach(b=>b.onclick=async()=>{
 if(!allow("masters"))return;
 const id=b.dataset.saveApproval;const row=db.masters.find(t=>t.id===id);
 const input=target.querySelector('[data-approval="'+id+'"]');if(!row||!input)return;
 b.disabled=true;
 try{const {error}=await client.from("uf_master_tracks").update({approval:input.value}).eq("id",id);
 if(error)throw error;
 await load();alert("Track approval updated privately. DistroKid publication is a separate process.");
 }catch(e){alert("Could not update track: "+err(e),"error")}
 finally{b.disabled=false}
});
if($("#mh-import"))$("#mh-import").onclick=importPublic;
}
const specs={
artists:[["slug","Slug","text",true],["name","Artist name","text",true],["genre","Genre","text"],["status","Stage","select",true,["official","development","archived"]],["public_profile_url","Public URL","url"],["owner_notes","Internal notes","textarea"]],
releases:[["artist_id","Artist","artist",true],["title","Release title","text",true],["release_kind","Release type","select",true,["single","ep","album","other"]],["status","Stage","select",true,["planning","recording","mixing","submitted","scheduled","released","on_hold"]],["planned_date","Planned date","date"],["distributor","Distributor","text"],["distribution_url","Streaming URL","url"],["private_notes","Private notes","textarea"]],
applications:[["artist_name","Artist name","text",true],["contact_name","Contact name","text"],["contact_email","Contact email","email"],["country","Country","text"],["genre","Genre","text"],["music_url","Music URL","url"],["social_url","Social URL","url"],["artist_message","Application message","textarea"],["status","Review stage","select",true,["received","listening","shortlisted","accepted","declined","closed"]],["internal_notes","Review notes","textarea"]],
tasks:[["title","Task","text",true],["description","Details","textarea"],["related_artist_id","Related artist","artist"],["due_date","Due date","date"],["priority","Priority","select",true,["low","normal","high"]],["status","Stage","select",true,["todo","in_progress","blocked","done"]]]
};
function field(x,item){
const [key,label,type,required,choices]=x,v=item?.[key]??"";
let control;
if(type==="textarea")control='<textarea name="'+key+'" id="f-'+key+'" maxlength="5000">'+esc(v)+'</textarea>';
else if(type==="select")control='<select name="'+key+'" id="f-'+key+'">'+choices.map(o=>opt(o,o.replaceAll("_"," "),v)).join("")+'</select>';
else if(type==="artist")control='<select name="'+key+'" id="f-'+key+'"><option value="">Select artist</option>'+db.artists.map(a=>opt(a.id,a.name,v)).join("")+'</select>';
else control='<input name="'+key+'" id="f-'+key+'" type="'+type+'" value="'+esc(v)+'" maxlength="500"'+(required?" required":"")+'>';
return '<div class="mh-field '+(type==="textarea"?"full":"")+'"><label for="f-'+key+'">'+esc(label)+(required?" *":"")+'</label>'+control+'</div>';
}
function close(){$("#mh-modal").classList.remove("show");$("#mh-modal").setAttribute("aria-hidden","true")}
function editor(k,id){
if(!allow(k))return;const item=id?db[k].find(a=>a.id===id):null;if(id&&!item)return;
$("#mh-modal-title").textContent=(item?"Edit ":"Add ")+k.slice(0,-1);
$("#mh-editor").innerHTML='<form class="mh-form" id="mh-record-form">'+specs[k].map(x=>field(x,item)).join("")+'<div class="mh-form-actions"><button class="mh-button" type="submit">Save record</button><button class="mh-button alt" id="mh-cancel" type="button">Cancel</button></div><p class="mh-status" id="mh-record-status" role="status"></p></form>';
$("#mh-modal").classList.add("show");$("#mh-modal").setAttribute("aria-hidden","false");$("#mh-cancel").onclick=close;
$("#mh-record-form").onsubmit=async e=>{
e.preventDefault();const form=e.currentTarget,data=Object.fromEntries(new FormData(form));
for(const [key,,type] of specs[k]){if(type==="url"&&data[key]&&!isUrl(data[key]))return $("#mh-record-status").textContent="Invalid link for "+key;if((type==="date"||type==="artist")&&!data[key])data[key]=null}
if(k==="artists"&&!/^[a-z0-9-]+$/.test(data.slug))return $("#mh-record-status").textContent="Artist slug must be lowercase with hyphens.";
if(k==="applications"&&!item)data.source="manual";
data.updated_at=new Date().toISOString();
const b=form.querySelector('[type="submit"]');b.disabled=true;$("#mh-record-status").textContent="Saving…";
try{const r=item?await client.from(T[k]).update(data).eq("id",id).select("id").single():await client.from(T[k]).insert(data).select("id").single();if(r.error)throw r.error;close();await load();alert("Record saved securely.")}
catch(e){$("#mh-record-status").textContent="Save failed: "+err(e)}finally{b.disabled=false}
};
$("#mh-record-form").querySelector("input,select,textarea")?.focus();
}
async function erase(k,id){
if(role!=="owner"||!confirm("Permanently delete this private record?"))return;
const r=await client.from(T[k]).delete().eq("id",id);if(r.error)return alert(r.error.message,"error");await load();alert("Record deleted.");
}
async function importPublic(){
const src=window.UF_ARTISTS||[];if(src.length!==8)return alert("Public artist roster is unavailable.","error");
if(!confirm("Import eight public artists into the private roster? Existing matching names and genres will be updated; private notes remain untouched."))return;
const rows=src.map(a=>({slug:a.slug,name:a.name,genre:a.genre,status:a.status==="official"?"official":"development",public_profile_url:"https://jayccreationzz.github.io/unbound-frequency/artists/"+a.slug+".html",updated_at:new Date().toISOString()}));
const r=await client.from(T.artists).upsert(rows,{onConflict:"slug"});if(r.error)return alert(r.error.message,"error");await load();alert("Eight artists imported.");
}
async function verifySession(){
const auth=await client.auth.getUser();if(auth.error||!auth.data?.user){me=null;role=null;show("mh-login");return}
me=auth.data.user;
const r=await client.from("uf_staff").select("role").eq("user_id",me.id).maybeSingle();
if(r.error){$("#mh-denied-message").textContent="Role verification error: "+r.error.message;show("mh-denied");return}
if(!r.data){role=null;$("#mh-denied-message").textContent="This account is not on the authorised staff list. Ask the owner to add its Supabase Auth user ID.";show("mh-denied");return}
role=r.data.role;$("#mh-user").textContent=me.email||"Staff account";$("#mh-role").textContent=role.toUpperCase();show("mh-app");
try{await load()}catch(e){alert("Could not read the secure database: "+err(e),"error")}
}
$("#mh-email-form").onsubmit=async e=>{
e.preventDefault();const b=$("#mh-send-link");b.disabled=true;$("#mh-email-status").textContent="Checking for an existing secure session…";
try{const current=await client.auth.getUser();if(current.data?.user){await verifySession();b.disabled=false;return}}catch(_ignored){}
$("#mh-email-status").textContent="Requesting a secure sign-in link…";
try{const r=await client.auth.signInWithOtp({email:$("#mh-email").value.trim(),options:{shouldCreateUser:false,emailRedirectTo:"https://jayccreationzz.github.io/unbound-frequency/management.html"}});if(r.error)throw r.error;$("#mh-email-status").textContent="If the email belongs to an invited account, a sign-in link has been sent."}
catch(e){const message=err(e);$("#mh-email-status").textContent=/rate limit|too many requests|429/i.test(message)?"Supabase has temporarily limited outgoing sign-in emails. Please do not repeatedly request links. Use “Check existing sign-in” if you have opened a valid link.": "Sign-in failed: "+message}finally{b.disabled=false}
};
$("#mh-check-session").onclick=async()=>{const b=$("#mh-check-session");b.disabled=true;$("#mh-email-status").textContent="Checking your current browser session…";try{await verifySession();if(!me)$("#mh-email-status").textContent="No active session in this browser. Open the newest sign-in email here, then check again."}catch(e){$("#mh-email-status").textContent="Session check failed: "+err(e)}finally{b.disabled=false}};
$("#mh-password-form").onsubmit=async event=>{
 event.preventDefault();
 const first=$("#mh-password-new"),second=$("#mh-password-confirm"),status=$("#mh-password-status");
 if(!role||!me){status.textContent="Sign into an authorised account before changing its password.";return}
 if(first.value.length<12||first.value!==second.value){status.textContent="Choose a matching password of at least 12 characters.";return}
 const button=event.currentTarget.querySelector('button[type="submit"]');button.disabled=true;
 status.textContent="Saving password securely through Supabase Auth…";
 try{const r=await client.auth.updateUser({password:first.value});
 if(r.error)throw r.error;
 first.value="";second.value="";status.textContent="Password updated. You can now sign into Windows HQ with this account and your new password.";
 }catch(error){status.textContent="Password update failed: "+err(error)+". Supabase may require a recent sign-in."}
 finally{button.disabled=false}
};
$("#mh-logout").onclick=async()=>{await client?.auth.signOut();role=null;me=null;show("mh-login");alert("Signed out.")};
$("#mh-retry").onclick=verifySession;
$("#mh-tabs").onclick=e=>{const b=e.target.closest("[data-tab]");if(!b)return;if(b.dataset.tab==="audit"&&role!=="owner")return;tab=b.dataset.tab;draw()};
$("#mh-close").onclick=close;$("#mh-modal").onclick=e=>{if(e.target===$("#mh-modal"))close()};
document.addEventListener("keydown",e=>{if(e.key==="Escape")close()});
if(!/^https:\/\/[a-z0-9-]+\.supabase\.co\/?$/i.test(settings.url)||!/^(sb_publishable_|eyJ)/.test(settings.key)){show("mh-setup");return}
if(!window.supabase?.createClient){$("#mh-setup-detail").textContent="Supabase library could not be loaded.";show("mh-setup");return}
client=window.supabase.createClient(settings.url,settings.key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:true}});
client.auth.onAuthStateChange(event=>{
 if(event==="SIGNED_OUT"){role=null;me=null;show("mh-login");return}
 // Supabase may finish processing a redirected magic-link session after page initialization.
 // Defer role lookup until the auth callback has completed to avoid Auth client deadlocks.
 if(event==="SIGNED_IN"&&role===null)window.setTimeout(()=>{void verifySession()},0);
});
const callbackError=new URLSearchParams(location.search).get("error_description")||new URLSearchParams(location.hash.slice(1)).get("error_description");
if(callbackError)alert("Sign-in link could not be completed: "+callbackError,"error");
await verifySession();
})();
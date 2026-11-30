import React,{useEffect,useState} from 'react'
import api from './api'
import {WorkerTrust} from './trust'
export const durations=['1 day','7 days','1 month','1 year']
export const skills=['Cooking','Cleaning','Driving','Caregiving','Farm work','Household','Other']
const error=e=>e.response?.data?.detail||'Could not complete the request. Please try again.'

export function LicenceQueue(){
 const [rows,setRows]=useState([]),[msg,setMsg]=useState('')
 async function load(){try{setRows((await api.get('/api/driver-licences/queue')).data)}catch(e){setMsg(error(e))}}
 useEffect(()=>{load()},[])
 async function decide(e,reference){
   e.preventDefault();const form=new FormData(e.currentTarget)
   try{await api.post('/api/driver-licences/queue/'+reference,{outcome:e.nativeEvent.submitter.value,checked_original:form.has('checked'),valid_until:form.get('expiry')||null});await load();setMsg('Licence decision saved.')}
   catch(e){setMsg(error(e))}
 }
 return <section><h2>Driving licence checks</h2><button onClick={load}>Refresh licence requests</button>
 {!rows.length&&<p>No pending licence checks.</p>}{rows.map(r=><form key={r.reference} className="form-card" onSubmit={e=>decide(e,r.reference)}><h3>{r.name} · Account #{r.user_id}</h3><p>Match the original licence to the worker and check its validity and permitted vehicle class in person.</p>
 <label>Licence expiry date<input type="date" name="expiry"/></label><label className="check"><input name="checked" type="checkbox"/> I checked the original driving licence.</label><div className="actions"><button className="btn green" value="approved">Approve licence</button><button value="declined">Decline</button></div></form>)}<p role="status">{msg}</p></section>
}

export function WorkerListing(){
 const [form,setForm]=useState(null),[lic,setLic]=useState(null),[msg,setMsg]=useState(''),[busy,setBusy]=useState(false)
 useEffect(()=>{api.get('/api/workers/me').then(r=>setForm({skills:'',bio:'',preferred_location:'',experience_years:0,expected_salary:'',...r.data})).catch(e=>setMsg(error(e)))
 api.get('/api/driver-licences/me').then(r=>setLic(r.data)).catch(e=>setMsg(error(e)))},[])
 const field=(k,v)=>setForm(f=>({...f,[k]:v}))
 async function save(e){e.preventDefault();setBusy(true);try{const {name,phone,...fields}=form;await api.put('/api/workers/me',{...fields,experience_years:Number(form.experience_years)});setMsg(form.listed?'Your listing is visible to signed-in hirers.':'Listing saved privately.')}catch(e){setMsg(error(e))}finally{setBusy(false)}}
 async function request(){try{const {data}=await api.post('/api/driver-licences/me');setLic({...lic,...data});setMsg('Request sent. Present your original licence to HelpMate staff.')}catch(e){setMsg(error(e))}}
 return <main className="page narrow"><h1>My worker listing</h1><p>Choose the work you offer and the lengths of hire you can take.</p>
 {form&&<form className="form-card" onSubmit={save}><label>Main service<select value={form.category} onChange={e=>field('category',e.target.value)}>{skills.map(s=><option key={s}>{s}</option>)}</select></label>
 {[['skills','Skills'],['preferred_location','Work location'],['experience_years','Years of experience'],['expected_salary','Expected pay'],['bio','About your work']].map(([k,label])=><label key={k}>{label}<input type={k==='experience_years'?'number':'text'} min="0" max={k==='experience_years'?60:undefined} value={form[k]} onChange={e=>field(k,e.target.value)}/></label>)}
 <fieldset><legend>Available for</legend><div className="term-checks">{durations.map(d=><label key={d}><input type="checkbox" checked={form.availability.includes(d)} onChange={e=>field('availability',e.target.checked?[...form.availability,d]:form.availability.filter(v=>v!==d))}/>{d}</label>)}</div></fieldset>
 <label className="check"><input type="checkbox" checked={form.listed} onChange={e=>field('listed',e.target.checked)}/> List me in the worker directory for signed-in hirers</label>
 {form.category==='Driving'&&lic?.status!=='approved'&&<p>A current, staff-checked licence is required to publish as a driver. You can save your listing privately first.</p>}
 <button className="btn green" disabled={busy}>Save listing</button></form>}
 <p role="status">{msg}</p><section className="trust-tools"><h2>Driving licence</h2><p>Drivers must show their original licence to HelpMate staff. We record the check and expiry date. Keep your licence number and image private.</p>{lic&&<><p>Status · <b>{lic.status==='new'?'Not checked':lic.status}</b>{lic.valid_until&&' · Expires '+lic.valid_until}</p>{lic.meeting&&<p>{lic.meeting}</p>}{!['pending','approved'].includes(lic.status)&&<button className="btn outline" onClick={request}>Request licence check</button>}</>}</section><WorkerTrust/></main>
}

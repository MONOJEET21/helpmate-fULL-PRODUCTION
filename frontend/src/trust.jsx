import React,{useEffect,useState} from 'react'
import {Link} from 'react-router-dom'
import {Camera, ShieldCheck, UserRound} from 'lucide-react'
import api from './api'
import {LicenceQueue} from './listing-options'
import {useAuth} from './auth'

const msg=e=>e.response?.data?.detail || e.message || 'Please try again'
async function encode(file){
  if(!file || file.size>2_000_000) throw new Error('Choose an image smaller than 2 MB.')
  return new Promise((resolve,reject)=>{
    const r=new FileReader()
    r.onload=()=>resolve(r.result.split(',')[1])
    r.onerror=()=>reject(new Error('Could not read that image.'))
    r.readAsDataURL(file)
  })
}

export function Avatar({id,hasPhoto,name,version=0}){
  const [url,setUrl]=useState('')
  useEffect(()=>{
    let active=true, src
    setUrl('')
    if(hasPhoto) api.get(`/api/workers/${id}/photo`,{responseType:'blob'}).then(r=>{
      if(active){src=URL.createObjectURL(r.data);setUrl(src)}
    }).catch(()=>{})
    return ()=>{active=false;if(src)URL.revokeObjectURL(src)}
  },[id,hasPhoto,version])
  return <span className="portrait">{url?<img src={url} alt={name+' profile'}/>:<UserRound aria-label="No profile photo"/>}</span>
}

export function Privacy(){
  return <main className="page narrow"><h1>Your information</h1><section className="form-card"><h2>Private verification</h2>
  <p>Only designated HelpMate reviewers can open pending evidence. We remove submitted work history, experience notes and supporting images from the review store when a reviewer approves or declines the request, or when you withdraw it. Unfinished submissions expire after 24 hours.</p>
  <p>Bring your choice of photo ID to your HelpMate reviewer in person. Aadhaar is optional. Please keep ID numbers, ID images, home addresses and other people’s contact details out of uploads.</p>
  <h2>Driver licence checks</h2><p>Staff check the original driving licence in person. We retain its review status and expiry date. We do not collect a licence number or image.</p><h2>What stays on HelpMate</h2><p>We keep your account and role, the profile information you choose to share, your applications, hiring conversations, agreed fares and orders, and a record of your review status. Your profile photo remains until you remove or replace it. Signed-in hirers can see it and your approved review badge. After full payment, staff can share the hirer’s and helper’s contact details with each other. Removing a photo from the app does not erase database backups immediately.</p>
  <p>The badge records a HelpMate staff review of identity and experience. It does not certify criminal history. You can use the jobs service without requesting a review.</p></section></main>
}

export function WorkerTrust(){
  const {user}=useAuth()
  const [state,setState]=useState({}),[error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false),[version,setVersion]=useState(0)
  async function refresh(){const {data}=await api.get('/api/verification/me');setState(data)}
  useEffect(()=>{refresh().catch(e=>setError(msg(e)))},[])
  useEffect(()=>{
    if(state.status!=='pending')return
    const timer=setInterval(()=>refresh().catch(e=>setError(msg(e))),15000)
    return ()=>clearInterval(timer)
  },[state.status])
  async function act(fn,text){
    setError('');setBusy(true);setNotice('')
    try{await fn();await refresh();setVersion(v=>v+1);setNotice(text)}
    catch(e){setError(msg(e))}
    finally{setBusy(false)}
  }
  function submit(e){
    e.preventDefault()
    const form=e.currentTarget, data=new FormData(form)
    act(async()=>{
      const file=data.get('evidence')
      await api.post('/api/verification/me',{
        consent:data.has('consent'),identity_method:data.get('method'),history:data.get('history'),
        experience:data.get('experience'),experience_image:file?.size?await encode(file):null})
      form.reset()
    },'Review requested. Keep your reference for your in-person check.')
  }
  return <section className="trust-tools"><h2>Profile photo</h2><div className="photo-tools">
    <Avatar id={user.id} hasPhoto={state.has_photo} name={user.name} version={version}/>
    <label className="upload-label"><Camera size={17}/> Choose portrait<input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={e=>{
      const file=e.target.files[0];e.target.value=''
      if(file)act(async()=>api.put('/api/workers/me/photo',{image:await encode(file)}),'Photo updated.')
    }}/></label>{state.has_photo&&<button type="button" disabled={busy} onClick={()=>act(()=>api.delete('/api/workers/me/photo'),'Photo removed.')}>Remove photo</button>}</div>
    <p>Hirers can see your portrait. Upload a photo of yourself, up to 2 MB.</p>
    <h2><ShieldCheck/> Worker verification</h2>{state.meeting&&<p><b>In-person checks</b> · {state.meeting}</p>}
    {state.status&&<p role="status">Review status · <b>{state.status==='new'?'Not requested':state.status}</b></p>}
    {state.status==='pending'?<div className="notice"><p>Show this reference and your chosen ID to HelpMate staff in person before {new Date(state.expires_at).toLocaleString()}.</p><code>{state.ticket}</code><p><button disabled={busy} onClick={()=>act(()=>api.delete('/api/verification/me/'+state.ticket),'Review withdrawn. Temporary evidence removed.')}>Withdraw and delete evidence</button></p></div>
    :state.status&&state.status!=='approved'&&<details><summary>Request a private review</summary><form className="form-card" onSubmit={submit}>
      <p>Optional for workers aged 18+. Arrange an in-person ID check with HelpMate staff. Share only the details needed to review your work.</p>
      <label>ID to show in person<select name="method"><option value="alternate_photo_id">Other photo ID</option>{state.aadhaar_available&&<option value="masked_aadhaar_in_person">Masked Aadhaar (optional)</option>}</select></label>
      <label>Past work history<textarea name="history" minLength="2" maxLength="1200" required placeholder="Roles and approximate dates. First job? Say so."/></label>
      <label>Experience to check<textarea name="experience" minLength="2" maxLength="1200" required placeholder="Duties you handled and how long you did them."/></label>
      <label>Optional work certificate or reference image<input name="evidence" type="file" accept="image/jpeg,image/png,image/webp"/></label>
      <p>Hide addresses, signatures, ID numbers and contact details. Never upload an Aadhaar or other ID image.</p>
      <label className="check"><input type="checkbox" name="consent" required/> I agree to a designated reviewer seeing this material. Evidence is deleted after a decision or withdrawal and expires after 24 hours. My account, profile photo and review status remain.</label>
      <button disabled={busy} className="btn green">Send for review</button></form></details>}
    <Link to="/privacy">How HelpMate handles your information</Link>
    <p aria-live="polite">{notice}</p>{error&&<p role="alert">{error}</p>}</section>
}

export function ReviewDesk(){
  const [rows,setRows]=useState([]),[item,setItem]=useState(null),[packet,setPacket]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  async function load(){const {data}=await api.get('/api/verification/queue');setRows(data)}
  useEffect(()=>{load().catch(e=>setError(msg(e)))},[])
  useEffect(()=>{
    setPacket(null);setError('')
    if(!item)return
    let active=true
    const close=()=>{if(active){setItem(null);setPacket(null);load().catch(e=>setError(msg(e)))}}
    async function read(){try{const {data}=await api.get('/api/verification/queue/'+item.ticket);if(active)setPacket(data)}
      catch(e){if(active){close();setError(msg(e))}}}
    read()
    const poll=setInterval(read,12000),expire=setTimeout(close,Math.max(0,new Date(item.expires_at)-Date.now()))
    return ()=>{active=false;clearInterval(poll);clearTimeout(expire)}
  },[item])
  async function decide(e){
    e.preventDefault();const form=new FormData(e.currentTarget),outcome=e.nativeEvent.submitter.value
    setBusy(true)
    try{
      await api.post('/api/verification/queue/'+item.ticket,{outcome,identity_checked:form.has('id'),experience_checked:form.has('work')})
      setPacket(null);setItem(null);await load()
    }catch(e){setError(msg(e))}finally{setBusy(false)}
  }
  return <main className="page"><h1>Verification desk</h1><LicenceQueue/><p>Review the worker’s ID in person and their work details here. Keep evidence inside this desk.</p><button className="btn outline" onClick={()=>load().catch(e=>setError(msg(e)))}>Refresh queue</button>
  {error&&<p role="alert">{error}</p>}<div className="desk"><section><h2>Waiting for review</h2>{!rows.length&&<p>No pending requests.</p>}{rows.map(r=><button className="case" key={r.ticket} onClick={()=>{setPacket(null);setItem(r)}}>{r.name}<small>Expires {new Date(r.expires_at).toLocaleString()}</small></button>)}</section>
  {item&&packet&&<form key={item.ticket} className="form-card" onSubmit={decide}><h2>{item.name}</h2><code>{item.ticket}</code>
  <p>In-person ID choice · {packet.identity_method==='alternate_photo_id'?'Other photo ID':'Masked Aadhaar'}</p><h3>Past work</h3><p>{packet.history}</p><h3>Experience</h3><p>{packet.experience}</p>
  {packet.experience_image&&<img className="proof-img" src={'data:image/jpeg;base64,'+packet.experience_image} alt="Private supporting work evidence"/>}
  <label className="check"><input name="id" type="checkbox"/> I completed the in-person identity check.</label><label className="check"><input name="work" type="checkbox"/> I reviewed the work history and experience.</label>
  <p>Closing the review deletes the temporary evidence.</p><div className="actions"><button disabled={busy} className="btn green" value="approved">Approve</button><button disabled={busy} value="declined">Decline</button><button type="button" onClick={()=>setItem(null)}>Close preview</button></div></form>}</div></main>
}

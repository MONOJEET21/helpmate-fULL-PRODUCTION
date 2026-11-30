import React,{useCallback,useEffect,useRef,useState} from 'react'
import {Check,ChevronRight,Clock3,IndianRupee,MessageCircle,Send,ShieldCheck,X} from 'lucide-react'
import api from './api'
import {useAuth} from './auth'
import {durations} from './listing-options'
import './hiring.css'

const currency=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2})
const money=n=>currency.format(n/100)
const err=e=>e.response?.data?.detail||e.message||'Could not complete the request. Please retry.'
const labels={submitted:'New application',quoted:'Fare proposed',awaiting_payment:'Payment due',paid:'Paid',declined:'Rejected',accepted:'Previously accepted'}
const label=a=>a.status==='declined'?'Rejected':labels[a.agreement?.status||a.status]
function time(v){return new Date(v).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}

function usePolling(load){
  useEffect(()=>{
    const controller=new AbortController()
    let running=false
    const run=async()=>{if(running||document.hidden)return;running=true;try{await load(controller.signal)}finally{running=false}}
    run()
    const timer=setInterval(run,6500)
    document.addEventListener('visibilitychange',run)
    return ()=>{clearInterval(timer);controller.abort();document.removeEventListener('visibilitychange',run)}
  },[load])
}
function Fare({h,admin=false}){
  return <dl className="hire-fare"><div><dt>Full hire · {h.duration}</dt><dd>{money(h.total_paise)}</dd></div>{admin&&<div><dt>HelpMate · {h.percent}%</dt><dd>{money(h.fee_paise)}</dd></div>}{h.helper_paise!=null&&<div><dt>{admin?'Helper’s share':'Your expected payout'}</dt><dd>{money(h.helper_paise)}</dd></div>}</dl>
}
export function FareFields({duration,initial}){
  const [amount,setAmount]=useState(initial?String(initial.total_paise/100):''),[term,setTerm]=useState(duration||initial?.duration||'1 day')
  return <div className="hire-quote"><label>Total fare for the whole hire (₹)<input name="fare" type="number" min=".01" max="999999.99" step=".01" required value={amount} onChange={e=>setAmount(e.target.value)} placeholder="Enter full amount"/></label>
    {duration?<input name="duration" type="hidden" value={duration}/>:<label>Duration<select name="duration" value={term} onChange={e=>setTerm(e.target.value)}>{durations.map(d=><option key={d}>{d}</option>)}</select></label>}
    <small>One total for {term}. Your expected payout appears with your submitted quote.</small></div>
}
async function pay(h){
  const {data}=await api.post('/api/hires/'+h.id+'/checkout')
  if(data.checkout_url)window.location.assign(data.checkout_url)
  else if(data.status==='awaiting_payment')throw new Error('Checkout expired. Press Pay again to start a new checkout.')
  return data
}
function Case({a,user,onChange}){
  const [thread,setThread]=useState(null),[msg,setMsg]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  const [edit,setEdit]=useState(false),[confirm,setConfirm]=useState(false)
  const end=useRef(null)
  const load=useCallback(async signal=>{
    try{const {data}=await api.get('/api/hires/applications/'+a.id+'/thread',{signal});if(!signal?.aborted)setThread(data)}
    catch(e){if(!signal?.aborted)setError(err(e))}
  },[a.id])
  usePolling(load)
  const h=thread?.agreement||a.agreement, status=thread?.status||a.status, hirer=user.role==='customer'
  async function act(fn){
    setBusy(true);setError('')
    try{await fn()}catch(e){setError(err(e))}
    finally{await load();onChange();setBusy(false)}
  }
  function send(e){e.preventDefault();act(async()=>{
    await api.post('/api/hires/applications/'+a.id+'/messages',{body:msg.trim()})
    setMsg('');requestAnimationFrame(()=>end.current?.scrollIntoView({block:'nearest'}))
  })}
  function save(e){e.preventDefault();const data=new FormData(e.currentTarget)
    act(async()=>{await api.put('/api/hires/applications/'+a.id+'/quote',{duration:data.get('duration'),total_paise:Math.round(Number(data.get('fare'))*100),revision:h?.revision||0});setEdit(false)})}
  function decision(result){act(async()=>{
    const {data}=await api.post('/api/jobs/applications/'+a.id+'/'+result,result==='accepted'?{revision:h.revision}:undefined)
    setConfirm(false)
    if(result==='accepted') await pay(data.agreement)
  })}
  return <article className="hire-case"><header><div className="hire-person">{(a.worker||'H').slice(0,1)}</div><div><small>{hirer?'Applicant':'Your application'} · #{a.id}</small><h2>{hirer?a.worker:a.job}</h2><p>{hirer?a.job:a.worker} · {a.location}</p></div></header>
    {h?<Fare h={h}/>:<p className="hire-note">The helper can propose a total fare for this hire.</p>}
    {status==='submitted'&&<div className="hire-actions">{hirer?<><button className="hire-main" disabled={busy||!h} onClick={()=>decision('accepted')}><Check/> Accept &amp; pay {h&&money(h.total_paise)}</button>
      {confirm?<><button className="hire-danger" disabled={busy} onClick={()=>decision('declined')}>Confirm rejection</button><button disabled={busy} onClick={()=>setConfirm(false)}>Keep application</button></>:<button disabled={busy} onClick={()=>setConfirm(true)}><X/> Reject</button>}</>:<button disabled={busy} onClick={()=>setEdit(!edit)}><IndianRupee/>{edit?'Close fare editor':h?'Change fare':'Propose fare'}</button>}</div>}
    {edit&&!hirer&&status==='submitted'&&<form onSubmit={save}><FareFields duration={a.duration} initial={h}/><button className="hire-main" disabled={busy}>Send updated fare</button></form>}
    {h?.status==='awaiting_payment'&&<div className="hire-note"><b>Accepted · full payment due</b><p>The agreed fare is locked. HelpMate can arrange the introduction after payment.</p>{hirer&&<button className="hire-main" disabled={busy} onClick={()=>act(()=>pay(h))}>Pay or check payment · {money(h.total_paise)}</button>}</div>}
    {h?.status==='paid'&&<div className="hire-note"><b><ShieldCheck size={16}/> Full payment confirmed</b>{thread?.contact?<p>{thread.contact.name} · <a href={'mailto:'+thread.contact.email}>{thread.contact.email}</a> {thread.contact.phone&&<a href={'tel:'+thread.contact.phone}>{thread.contact.phone}</a>}</p>:<p>HelpMate staff will arrange your introduction.</p>}</div>}
    <h3><MessageCircle/> In-app chat</h3><div className="hire-chat" aria-label="Conversation">{thread?.messages.map(m=><div className={m.own?'bubble own':'bubble'} key={m.id}><small>{m.own?'You':hirer?'Helper':'Hirer'} · {time(m.at)}</small><p>{m.body}</p></div>)}{!thread?.messages.length&&<p>Discuss the duties, dates and full fare here.</p>}<span ref={end}/></div>
    {status!=='declined'&&<form className="hire-compose" onSubmit={send}><input aria-label="Chat message" maxLength={1200} value={msg} placeholder="Write a message…" onChange={e=>setMsg(e.target.value)}/><button className="hire-main" disabled={busy||!msg.trim()}><Send/> Send</button></form>}
    {error&&<p role="alert" className="hire-error">{error}</p>}</article>
}
export function Applications({user,updated}){
  const [rows,setRows]=useState([]),[selected,select]=useState(null),[error,setError]=useState(''),[ready,setReady]=useState(false)
  const load=useCallback(async signal=>{try{const {data}=await api.get('/api/jobs/applications/mine',{signal});if(!signal?.aborted){setRows(data);setReady(true);setError('')}}catch(e){if(!signal?.aborted)setError(err(e))}},[user.id,updated])
  usePolling(load)
  const a=rows.find(x=>x.id===selected)||rows[0]
  return <section className="hire-inbox"><span className="hire-icon"><MessageCircle/></span><h1>{user.role==='customer'?'Hiring inbox':'My applications'}</h1><p>{user.role==='customer'?'Review applicants, agree a fare and pay for the full hire.':'Discuss the work, set your fare and follow your payment.'}</p>{error&&<p role="alert">{error}</p>}
  {rows.length?<div className="hire-grid"><nav aria-label="Applications">{rows.map(r=><button key={r.id} aria-pressed={a?.id===r.id} onClick={()=>select(r.id)}><strong>{user.role==='customer'?r.worker:r.job}</strong><span>{user.role==='customer'?r.job:r.location}</span><small>{label(r)}</small><ChevronRight/></button>)}</nav><Case key={a.id} a={a} user={user} onChange={()=>load()}/></div>:<div className="hire-empty"><Clock3/><h2>{ready?'No applications yet':'Loading applications…'}</h2></div>}</section>
}
export function HiringPage(){const {user}=useAuth();return <main className="page"><Applications user={user}/></main>}

export function HireLedger(){
 const [page,setPage]=useState(1),[ledger,setLedger]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState('')
 const load=useCallback(async signal=>{try{const {data}=await api.get('/api/hires/admin',{params:{page},signal});if(!signal?.aborted)setLedger(data)}catch(e){if(!signal?.aborted)setError(err(e))}},[page])
 usePolling(load)
 async function introduce(id){setBusy(id);try{await api.post('/api/hires/admin/'+id+'/introduce');await load()}catch(e){setError(err(e))}finally{setBusy('')}}
 return <section className="hire-ledger"><h2>Hiring payments</h2><p>HelpMate’s share of confirmed payments · <b>{money(ledger?.earned_paise||0)}</b></p>{error&&<p role="alert">{error}</p>}
 {ledger?.hires.map(h=><article className="hire-case" key={h.id}><small>{labels[h.status]} · Quote #{h.revision}</small><h3>{h.title}</h3><p>{h.hirer} hiring {h.helper}</p><Fare h={h} admin/>
 {h.contacts&&<div>{h.contacts.filter(Boolean).map((c,i)=><p key={i}>{c.name} · <a href={'mailto:'+c.email}>{c.email}</a> {c.phone&&<a href={'tel:'+c.phone}>{c.phone}</a>}</p>)}<button className="hire-main" disabled={h.introduced||busy===h.id} onClick={()=>introduce(h.id)}>{h.introduced?'Introduction released':'Share contact details with both parties'}</button></div>}</article>)}
 {ledger&&!ledger.hires.length&&<p>No negotiated fares yet.</p>}<div className="hire-actions"><button disabled={page===1} onClick={()=>setPage(p=>p-1)}>Previous</button><button disabled={!ledger?.more} onClick={()=>setPage(p=>p+1)}>Next</button></div></section>
}

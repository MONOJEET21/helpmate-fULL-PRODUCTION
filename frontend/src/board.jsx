import React,{useEffect,useRef,useState} from 'react'
import {Link,useSearchParams} from 'react-router-dom'
import {Search,MapPin,ArrowUpRight,Clock3,BriefcaseBusiness,Users,ChevronRight,SlidersHorizontal} from 'lucide-react'
import api from './api'
import {useAuth} from './auth'
import {FareFields} from './hiring'
import {Avatar} from './trust'
import {durations,skills} from './listing-options'

const error=e=>e.response?.data?.detail||'Could not load this information. Please try again.'
function PostJob({onSaved}){
 const [busy,setBusy]=useState(false),[msg,setMsg]=useState('')
 async function submit(e){
   e.preventDefault();setBusy(true)
   try{await api.post('/api/jobs',Object.fromEntries(new FormData(e.currentTarget)));onSaved()}catch(e){setMsg(error(e))}finally{setBusy(false)}
 }
 return <form className="form-card board-post" onSubmit={submit}><h2>Post a job offering</h2>
 <label>Job title<input name="title" required maxLength="140" placeholder="e.g. Family driver"/></label><label>Service<select name="category">{skills.map(s=><option key={s}>{s}</option>)}</select></label>
 <label>Location<input required name="location" maxLength="160"/></label><label>Hire duration<select name="duration" required defaultValue=""><option disabled value="">Choose a duration</option>{durations.map(d=><option key={d}>{d}</option>)}</select></label>
 <label>Pay and pay period<input name="salary" maxLength="80" placeholder="e.g. ₹900 per day"/></label><label>Duties and schedule<textarea required name="description" maxLength="5000"/></label>
 <button className="btn green" disabled={busy}>Publish job</button>{msg&&<p role="alert">{msg}</p>}</form>
}

export function Board(){
 const {user}=useAuth(),[params,setParams]=useSearchParams()
 const workers=params.get('view')==='workers',term=params.get('q')||'',place=params.get('location')||'',cat=params.get('category')||'',duration=params.get('duration')||'',reviewed=params.get('reviewed')==='1'
 const [what,setWhat]=useState(term),[where,setWhere]=useState(place),[rows,setRows]=useState([]),[selected,select]=useState(null),[status,setStatus]=useState('loading'),[msg,setMsg]=useState(''),[post,setPost]=useState(false),[rev,refresh]=useState(0),[busy,setBusy]=useState(false)
 const details=useRef(null),locked=workers&&user?.role!=='customer'
 function change(fields){const p=new URLSearchParams(params);Object.entries(fields).forEach(([k,v])=>v?p.set(k,v):p.delete(k));setParams(p);setMsg('')}
 useEffect(()=>{setWhat(term);setWhere(place)},[term,place])
 useEffect(()=>{let active=true;setStatus('loading');setRows([]);select(null)
 if(locked){setStatus('ready');return}
 api.get(workers?'/api/workers':'/api/jobs',{params:{search:term||undefined,location:place||undefined,category:cat||undefined,duration:duration||undefined,reviewed:workers&&reviewed?true:undefined}}).then(({data})=>{if(active){setRows(data);select(data[0]?.id);setStatus('ready')}}).catch(e=>{if(active){setStatus('error');setMsg(error(e))}})
 return ()=>{active=false}
 },[term,place,cat,duration,workers,reviewed,user?.id,locked,rev])
 const row=rows.find(x=>x.id===selected)
 async function apply(e){
   e.preventDefault()
   const form=new FormData(e.currentTarget)
   setBusy(true)
   try{
     await api.post('/api/jobs/'+row.id+'/apply',{total_paise:Math.round(Number(form.get('fare'))*100),duration:form.get('duration')})
     setMsg('Application and full-duration fare sent. Open Applications to chat with the hirer.')
   }catch(e){setMsg(error(e))}finally{setBusy(false)}
 }
 const title=workers?'Find local help':'Find local work'
 function pick(id){select(id);setMsg('');if(window.matchMedia('(max-width:760px)').matches)requestAnimationFrame(()=>details.current?.scrollIntoView({block:'start'}))}
 return <main className="opportunity"><section className="board-hero"><div className="board-wrap"><div className="board-intro"><div><h1>{title}<span>.</span></h1><p>{workers?'Explore skills and availability in your neighbourhood.':'Explore jobs that fit your skills and your schedule.'}</p></div>
 <div className="hero-actions">{!user&&<Link className="hero-secondary" to="/register?role=customer">Post a job</Link>}{user?.role==='customer'?<button className="hero-action" onClick={()=>setPost(!post)}>{post?'Close form':'Post a job'} <ArrowUpRight size={17}/></button>:(!user||user.role==='worker')&&<Link className="hero-action" to={user?.role==='worker'?'/worker-profile':'/register?role=worker'}>List my services <ArrowUpRight size={17}/></Link>}</div></div>
 <form className="board-search" onSubmit={e=>{e.preventDefault();change({q:what.trim(),location:where.trim()})}}><label><Search/><input value={what} onChange={e=>setWhat(e.target.value)} aria-label="Job title or skill" placeholder={workers?'Worker name or skill':'Job title or keyword'}/></label><label><MapPin/><input value={where} onChange={e=>setWhere(e.target.value)} aria-label="Town or location" placeholder="Town or location"/></label><button>{workers?'Find workers':'Find jobs'}</button></form></div></section>
 <div className="board-wrap">{post&&user?.role==='customer'&&<PostJob onSaved={()=>{setPost(false);setParams({});refresh(n=>n+1);setMsg('Job published.')}}/>}
 <div className="board-controls"><div className="board-tabs">{[['','Jobs',BriefcaseBusiness],['workers','Workers',Users]].map(([v,t,I])=><button key={t} aria-pressed={workers===!!v} onClick={()=>change({view:v,reviewed:''})}><I size={16}/>{t}</button>)}</div>
 <label><SlidersHorizontal size={15}/><select aria-label="Service filter" value={cat} onChange={e=>change({category:e.target.value})}><option value="">All services</option>{skills.map(s=><option key={s}>{s}</option>)}</select></label>
 <label><Clock3 size={15}/><select aria-label="Duration filter" value={duration} onChange={e=>change({duration:e.target.value})}><option value="">Any duration</option>{durations.map(d=><option key={d}>{d}</option>)}</select></label>
 {workers&&!locked&&<label><input type="checkbox" checked={reviewed} onChange={e=>change({reviewed:e.target.checked?'1':''})}/>Reviewed only</label>}
 {(cat||duration||term||place||reviewed)&&<button className="board-reset" onClick={()=>change({category:'',duration:'',q:'',location:'',reviewed:''})}>Clear filters</button>}</div>
 {msg&&<p className="notice" role="status">{msg}</p>}
 {locked?<section className="board-empty-state"><Users/><h2>Find a worker for your next hire</h2><p>Hiring accounts can browse profiles. HelpMate releases contact details after a paid introduction.</p>{!user&&<Link to="/login" state={{boardQuery:params.toString()}}>Sign in as a hirer →</Link>}{user?.role==='worker'&&<Link to="/worker-profile">Manage my listing →</Link>}</section>:
 <><div className="board-count"><h2>{workers?'Worker directory':'Job openings'}</h2>{status==='ready'&&<span>{rows.length} {rows.length===1?'result':'results'}</span>}</div>
 {status==='loading'?<p role="status">Loading listings…</p>:status==='error'?<button onClick={()=>refresh(n=>n+1)}>Retry</button>:!rows.length?<section className="board-empty-state"><Search/><h3>No {workers?'workers':'jobs'} match yet</h3><p>{cat||term||place||duration?'Try another service, duration or location.':workers?'Published worker profiles will appear here.':'Hiring accounts can post the first opening.'}</p></section>:
 <div className="board-panes"><div className="board-results">{rows.map(r=><button className="result-card" key={r.id} aria-pressed={r.id===selected} onClick={()=>pick(r.id)}><small>{r.category}</small><strong>{workers?r.name:r.title}</strong><span><MapPin size={14}/>{(workers?r.preferred_location:r.location)||'Location flexible'}</span><b>{(workers?r.availability.join(' · '):r.duration)||'Duration flexible'}</b><ChevronRight className="card-arrow" size={18}/></button>)}</div>
 {row&&<article ref={details} className="detail-card"><div className="detail-top"><small>{row.category}</small>{workers&&<Avatar id={row.id} hasPhoto={row.has_photo} name={row.name}/>}<h2>{workers?row.name:row.title}</h2><p><MapPin size={17}/>{(workers?row.preferred_location:row.location)||'Location flexible'}</p></div>
 <dl><div><dt>Hire duration</dt><dd>{(workers?row.availability.join(' · '):row.duration)||'Discuss with '+(workers?'worker':'hirer')}</dd></div><div><dt>{workers?'Expected pay':'Pay'}</dt><dd>{(workers?row.expected_salary:row.salary)||'Negotiable'}</dd></div></dl><h3>{workers?'Skills and experience':'About this job'}</h3><p>{workers?[row.skills,row.experience_years+' years of experience',row.bio].filter(Boolean).join(' · '):row.description}</p>
 {row.requires_licence&&<p className="lic-note">A current HelpMate-checked driving licence is required.</p>}{row.licensed_driver&&<p className="lic-note">Driving licence checked</p>}{row.reviewed&&<p>✓ HelpMate-reviewed worker</p>}
 {workers?<Link className="board-primary" to="/applications">Open hiring inbox</Link>:user?.role==='worker'?<form className="hire-apply" key={row.id} onSubmit={apply}><FareFields duration={row.duration}/><button disabled={busy}>Apply with this fare <ArrowUpRight size={16}/></button></form>:!user&&<Link className="board-primary" to="/login">Sign in to apply</Link>}</article>}</div>}</>}
 {user&&['worker','customer'].includes(user.role)&&<div className="board-apps"><Link className="board-primary" to="/applications">{user.role==='customer'?'Review applicants':'Open my applications'} <ArrowUpRight size={16}/></Link></div>}</div></main>
}

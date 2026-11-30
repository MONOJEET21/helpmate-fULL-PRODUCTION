import React,{useEffect,useState} from 'react'
import {Link} from 'react-router-dom'
import {ArrowUpRight,BriefcaseBusiness,ChefHat,House,Car,HeartHandshake,Leaf,MapPin,Search,ShieldCheck} from 'lucide-react'
import api from './api'
import {useAuth} from './auth'

export const categories=[['Cooking',ChefHat],['Cleaning',House],['Driving',Car],['Caregiving',HeartHandshake],['Farm work',Leaf]]
export function CommunityHome(){
  const {user}=useAuth()
  const [mode,setMode]=useState('work'),[term,setTerm]=useState(''),[jobs,setJobs]=useState([]),[failed,setFailed]=useState(false)
  useEffect(()=>{api.get('/api/jobs').then(r=>setJobs(r.data)).catch(()=>setFailed(true))},[])
  const hire=mode==='hire'
  const dest=hire?(user?.role==='customer'?'/jobs#directory':user?'/jobs':'/register'):'/jobs'
  return <main className="community"><section className="neighbourhood"><div className="hero-copy"><p className="kicker"><MapPin size={16}/> HelpMate local jobs</p>
    <h1>Good work.<br/><em>Close to home.</em></h1>
    <p className="lead">Find the next pair of helping hands in your neighbourhood, or put your own skills to work.</p>
    <div className="switcher" aria-label="Choose your goal">{[['work','Find work'],['hire','Hire help']].map(([key,label])=><button key={key} aria-pressed={mode===key} onClick={()=>setMode(key)}>{label}</button>)}</div>
    {hire?<div className="mode-detail"><p>Discover workers by location, view their experience and post a job.</p><Link className="btn green" to={dest}>Find local help <ArrowUpRight size={17}/></Link></div>:
    <form action="/jobs" className="work-search"><label><Search size={19}/><input name="q" aria-label="Job title or location" value={term} onChange={e=>setTerm(e.target.value)} placeholder="Job title or location"/></label><button>Search jobs</button></form>}</div>
    <aside className="bulletin"><div className="board-head"><BriefcaseBusiness/><span>Community job board</span></div>
    <h2>Local openings</h2><div className="board-rows">{jobs.slice(0,3).map(j=><Link key={j.id} to={'/jobs?q='+encodeURIComponent(j.title)}><span><small>{j.category}</small><b>{j.title}</b><small>{j.location}</small></span><ArrowUpRight/></Link>)}
    {!jobs.length&&<div className="board-empty"><House size={36}/><h3>{failed?'Board unavailable':'The board is open'}</h3><p>{failed?'Try the jobs page again in a moment.':'Have a role to fill? Post a local opening for workers to discover.'}</p></div>}</div><Link className="board-link" to="/jobs">Open jobs board <ArrowUpRight size={18}/></Link></aside></section>
    <section className="skill-lanes"><h2>Explore by skill</h2><div>{categories.map(([name,Icon])=><Link to={'/jobs?category='+encodeURIComponent(name)} key={name}><Icon/><b>{name}</b><ArrowUpRight size={16}/></Link>)}</div></section>
    <section className="community-links"><article><ShieldCheck/><h2>Your worker profile</h2><p>Add a portrait, share your skills and request a private HelpMate review.</p><Link to={user?.role==='worker'?'/worker-profile':user?'/jobs':'/register?role=worker'}>Explore worker profiles ↗</Link></article>
    <article><Leaf/><h2>AgriBrain</h2><p>Open your farm map, follow field readings and browse the local marketplace.</p><Link to="/agribrain">Visit AgriBrain ↗</Link></article></section></main>
}

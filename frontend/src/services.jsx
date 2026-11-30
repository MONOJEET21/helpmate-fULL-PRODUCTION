import React, {useRef, useState} from 'react'
import {Link, useNavigate} from 'react-router-dom'
import {ArrowRight, ArrowUpRight, Check, Clock3, MapPin, Search, ShieldCheck} from 'lucide-react'
import {useAuth} from './auth'
import {durations} from './listing-options'
import cook from './assets/services/cook.webp'
import driver from './assets/services/driver.webp'
import cleaner from './assets/services/cleaner.webp'
import household from './assets/services/housekeeper.webp'
import care from './assets/services/caregiver.webp'
import farm from './assets/services/farm.webp'
import './services.css'

const services = [
  {name:'Cooks', category:'Cooking', image:cook, alt:'Cook preparing vegetables in a kitchen', title:'Home cooking', detail:'Find a cook for daily meals, meal prep or help in the kitchen.', points:['Discuss your menu and dietary preferences','Agree on meals, timings and pay']},
  {name:'Drivers', category:'Driving', image:driver, alt:'Driver at the wheel of a car', title:'Personal drivers', detail:'Explore drivers for your daily commute, family outings or a longer engagement.', points:['HelpMate checks current driving licences','Discuss your route, vehicle and schedule']},
  {name:'Cleaners', category:'Cleaning', image:cleaner, alt:'Cleaner wiping a kitchen stove', title:'Home cleaning', detail:'Find help for kitchen cleaning, room upkeep or a one-day clean.', points:['Choose the rooms and tasks you need','Discuss supplies and working hours']},
  {name:'Housekeepers', category:'Household', image:household, alt:'Housekeeper arranging fresh towels', title:'Household help', detail:'Find help with laundry, organising rooms and everyday household tasks.', points:['Share the chores you need help with','Arrange a one-time or recurring schedule']},
  {name:'Caregivers', category:'Caregiving', image:care, alt:'Caregiver supporting an older adult at home', title:'Everyday care', detail:'Explore workers offering companionship and support with daily routines.', points:['Explain the kind of support you need','Discuss relevant experience and availability']},
  {name:'Farm workers', category:'Farm work', image:farm, alt:'Farm worker holding a basket of vegetables', title:'Farm work', detail:'Connect with workers for field preparation, seasonal tasks and harvest support.', points:['Describe your crop and field tasks','Agree on dates, location and pay']},
]

export function ServiceHome(){
  const {user}=useAuth(), navigate=useNavigate()
  const [chosen,setChosen]=useState(services[0]), [town,setTown]=useState(''), [term,setTerm]=useState(''), [duration,setDuration]=useState('')
  const detail=useRef(null)
  const board=(view,category='',keyword='')=>{
    const params=new URLSearchParams()
    if(view==='workers')params.set('view','workers')
    for(const [k,v] of Object.entries({category,q:keyword,location:town.trim(),duration}))if(v)params.set(k,v)
    return '/jobs?'+params.toString()
  }
  function select(service,scroll=false){
    setChosen(service)
    if(scroll || window.matchMedia('(max-width:760px)').matches)detail.current?.scrollIntoView({block:'start',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
  }
  function search(e){
    e.preventDefault()
    const q=term.trim().toLowerCase()
    const service=q&&services.find(s=>[s.name.toLowerCase(),s.category.toLowerCase(),s.name.toLowerCase().replace(/s$/,'')].includes(q))
    navigate(board(user?.role==='worker'?'jobs':'workers',service?service.category:'',service?'':term.trim()))
  }
  return <main className="service-home">
    <section className="service-hero"><div className="service-intro"><h1>Local help for<br/><em>everyday life.</em></h1>
      <p>Find a cook, driver or helping hand in your neighbourhood.</p>
      <form onSubmit={search} className="service-search"><label><MapPin/><input aria-label="Town or neighbourhood" value={town} onChange={e=>setTown(e.target.value)} placeholder="Town or neighbourhood"/></label>
      <label><Search/><input aria-label="Search services" placeholder="Search cooks, drivers…" value={term} onChange={e=>setTerm(e.target.value)}/></label>
      <button aria-label="Search local services"><ArrowRight/></button></form>
      <Link className="work-link" to={user?.role==='worker'?'/worker-profile':'/jobs'}>{user?.role==='worker'?'Manage my worker listing':'Looking for work? Browse jobs'} <ArrowUpRight size={16}/></Link>
    </div><div className="cover-gallery">{services.slice(0,3).map(s=><button type="button" key={s.name} onClick={()=>select(s,true)} aria-label={'Explore '+s.name.toLowerCase()}><img src={s.image} alt={s.alt}/><span>{s.name}<ArrowUpRight size={16}/></span></button>)}</div></section>
    <div className="service-catalog"><aside className="service-picker"><h2>Select a service</h2><div>{services.map(s=><button key={s.name} aria-pressed={chosen===s} onClick={()=>select(s)}><img src={s.image} alt=""/><span>{s.name}</span></button>)}</div></aside>
    <section className="service-detail" ref={detail} aria-live="polite"><h2>{chosen.title}</h2><div className="service-description"><div><h3>{chosen.name}</h3><p>{chosen.detail}</p></div><img src={chosen.image} alt={chosen.alt}/></div>
       <ul>{chosen.points.map(p=><li key={p}>{p}</li>)}</ul>
       <div className="service-links"><Link to={board('workers',chosen.category)}>Find {chosen.name.toLowerCase()} <ArrowRight size={16}/></Link><Link to={board('jobs',chosen.category)}>Browse related jobs</Link></div>
    </section><aside className="service-options"><div><h2><Clock3/> Hire duration</h2><div className="hire-terms">{['',...durations].map(d=><button aria-pressed={duration===d} onClick={()=>setDuration(d)} key={d}>{d||'Any duration'}</button>)}</div></div>
    <div><h2><ShieldCheck/> HelpMate checks</h2><p><Check/> Filter workers by staff review</p><p><Check/> Licence checks for drivers</p><Link to="/privacy">How verification works</Link></div></aside></div>
  </main>
}

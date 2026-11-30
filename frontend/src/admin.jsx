import React, {useEffect, useState} from 'react'
import {HireLedger} from './hiring'
import {Orders} from './orders'
import {useAuth} from './auth'
import api from './api'

const message = error => error.response?.data?.detail || 'Could not reach HelpMate. Please retry.'

function Manage({kind}){
  const {user} = useAuth()
  const people = kind === 'users'
  const [input,setInput] = useState(''), [search,setSearch] = useState('')
  const [page,setPage] = useState([null]), [revision,setRevision] = useState(0)
  const [rows,setRows] = useState([]), [next,setNext] = useState(null)
  const [loading,setLoading] = useState(true), [busy,setBusy] = useState(false)
  const [chosen,setChosen] = useState(null), [error,setError] = useState(''), [notice,setNotice] = useState('')
  useEffect(()=>{
    let active=true
    setLoading(true);setError('');setChosen(null);setRows([]);setNext(null)
    api.get('/api/admin/'+kind,{params:{q:search,before:page.at(-1)}}).then(({data})=>{
      if(active){setRows(data.items);setNext(data.next)}
    }).catch(e=>{if(active)setError(message(e))}).finally(()=>{if(active)setLoading(false)})
    return ()=>{active=false}
  },[kind,search,page,revision])
  async function remove(){
    if(!chosen || busy)return
    setBusy(true);setError('')
    try{
      await api.delete(`/api/admin/${kind}/${chosen.id}`, {params:people?{}:{created_at:chosen.created_at}})
      setNotice((people?chosen.name:chosen.title)+' was deleted.')
      setChosen(null);setPage([null]);setRevision(v=>v+1)
    }catch(e){setError(message(e))}finally{setBusy(false)}
  }
  return <section><h2>{people?'People':'Job offerings'}</h2>
    <form className="searchrow" onSubmit={e=>{e.preventDefault();setSearch(input.trim());setPage([null]);setNotice('')}}>
      <input aria-label={people?'Search accounts':'Search jobs'} placeholder={people?'Name, email or role':'Job title, location or hirer'} value={input} maxLength={180} onChange={e=>setInput(e.target.value)}/>
      <button className="btn outline" disabled={busy}>Search</button></form>
    {error&&<p role="alert">{error}</p>}<p aria-live="polite">{notice}</p>
    {loading?<p>Loading…</p>:!rows.length&&!error&&<p>No matching {people?'accounts':'offerings'}.</p>}
    {rows.map(row=><article className="admin-row" key={row.id}><div><strong>{people?row.name:row.title}</strong>
      <p>{people?`${row.email} · ${row.role}`:`${row.owner} · ${row.location}`} · #{row.id}</p></div>
      {chosen?.id===row.id?<div className="admin-confirm"><strong>Delete {people?row.name:row.title}?</strong>
        <p>{people?'This removes account access, profile, jobs, applications and verification material. Order records stay available for payment reconciliation.':'This permanently removes this job and every application for it.'}</p>
        <button className="btn outline" autoFocus disabled={busy} onClick={()=>setChosen(null)}>Cancel</button>{' '}
        <button className="btn danger" disabled={busy} onClick={remove}>Confirm deletion</button></div>
        :people&&row.id===user.id?<small>Your account</small>:<button className="btn outline" disabled={busy} onClick={()=>{setChosen(row);setError('');setNotice('')}}>Delete {people?'account':'job'}</button>}</article>)}
    {(next||page.length>1)&&<div className="actions"><button disabled={loading||busy||page.length===1} onClick={()=>setPage(p=>p.slice(0,-1))}>Previous</button><button disabled={loading||busy||!next} onClick={()=>setPage(p=>[...p,next])}>Next</button></div>}
  </section>
}

export function AdminPanel(){
  const [tab,setTab]=useState('jobs')
  return <main className="page"><h1>Admin panel</h1><nav className="filter-chips" aria-label="Admin sections">
    {[['jobs','Job offerings'],['users','People'],['hires','Hiring payments'],['orders','Market orders']].map(([key,label])=><button key={key} aria-pressed={tab===key} onClick={()=>setTab(key)}>{label}</button>)}</nav>
    {tab==='hires'?<HireLedger/>:tab==='orders'?<Orders admin/>:<Manage kind={tab} key={tab}/>}</main>
}

import React, {useEffect, useRef, useState} from 'react'
import {Link, useNavigate} from 'react-router-dom'
import api from './api'
import {useAuth} from './auth'
const money = n => new Intl.NumberFormat('en-IN', {style:'currency',currency:'INR'}).format(n/100)
const errorText = e => e.response?.data?.detail || 'Request failed. Please retry.'
const statuses = {cash_due:'Cash due', pending:'Awaiting card payment', paid:'Paid', expired:'Checkout expired'}

export function Buy({listing, methods}) {
  const {user} = useAuth(), navigate = useNavigate()
  const [qty,setQty] = useState('1'), [method,setMethod] = useState('cash')
  const [busy,setBusy] = useState(false), [err,setErr] = useState('')
  const attempt = useRef(null)
  if (!user) return <Link to="/login">Sign in to order</Link>
  if (listing.seller_id === user.id) return null
  async function submit(e) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    const params = {listing_id:listing.id,quantity:Number(qty),payment_method:method}
    const signature = JSON.stringify(params)
    if (attempt.current?.signature !== signature) attempt.current = {signature,id:crypto.randomUUID()}
    try {
      const {data} = await api.post('/api/orders',{...params, request_id:attempt.current.id})
      if (data.checkout_url) window.location.assign(data.checkout_url)
      else navigate('/orders')
    } catch(e) { setErr(errorText(e)) } finally { setBusy(false) }
  }
  return <form onSubmit={submit}><label>Quantity <input required type="number" min="1" max="1000" step="1" value={qty} onChange={e=>setQty(e.target.value)}/></label>
    <label>Payment <select value={method} onChange={e=>setMethod(e.target.value)}>{methods.map(m=><option key={m} value={m}>{m==='cash'?'Cash at pickup':'Card'}</option>)}</select></label>
    <button className="btn green" disabled={busy||!methods.length}>Order · {money(Math.round(listing.price*100)*Number(qty))}</button>{err&&<p role="alert">{err}</p>}</form>
}

export function Orders({admin=false}) {
  const {user}=useAuth(), [sales,setSales]=useState([])
  const [orders,setOrders]=useState([]),[stats,setStats]=useState(null),[err,setErr]=useState('')
  async function load(){
    try {
      const {data}=await api.get(admin?'/api/admin/overview':'/api/orders')
      setOrders(admin?data.orders:data)
      if(admin)setStats(data)
      if(!admin && user.role==='farmer')setSales((await api.get('/api/orders/sales')).data)
    } catch(e){setErr(errorText(e))}
  }
  useEffect(()=>{load()},[admin])
  async function act(o) {
    try {
      const endpoint=admin?'cash-received':'resume'
      const {data}=await api.post(`/api/orders/${o.id}/${endpoint}`)
      if(data.checkout_url) window.location.assign(data.checkout_url)
      else await load()
    } catch(e){setErr(errorText(e))}
  }
  const Container=admin?"section":"main"
  return <Container className={admin?"":"page"}><h1>{admin?'Admin overview':'My orders'}</h1>{stats&&<p>{stats.accounts} accounts · {stats.jobs} jobs</p>}
    {err&&<p role="alert">{err}</p>}{!orders.length&&<p>No orders to show.</p>}
    {orders.map(o=><article className="listing" key={o.id}><h3>Order #{o.id}</h3><p>Listing #{o.listing_id} · {o.quantity} units · {money(o.total_paise)}</p><b>{statuses[o.status]}</b>
    {((admin&&o.status==='cash_due')||(!admin&&o.status==='pending'))&&<button className="btn outline" onClick={()=>act(o)}>{admin?'Confirm cash received':'Check or resume payment'}</button>}</article>)}{!admin&&user.role==='farmer'&&<section><h2>Orders for my listings</h2>{!sales.length&&<p>No sales yet.</p>}{sales.map(o=><article className="listing" key={o.id}><h3>{o.title} · #{o.id}</h3><p>{o.buyer} · {o.quantity} units · {money(o.total_paise)} · {statuses[o.status]}</p></article>)}</section>}</Container>
}

export function NewListing({onCreate}){
  const [err,setErr]=useState('')
  async function submit(e){
    e.preventDefault()
    const form=e.currentTarget
    try {const {data}=await api.post('/api/marketplace', Object.fromEntries(new FormData(form))); onCreate(data); form.reset();setErr('')}
    catch(e){setErr(errorText(e))}
  }
  return <form className="form-card" onSubmit={submit}><h2>Sell a product</h2>
    {['title','description','category','location','unit'].map(k=><label key={k}>{k}<input name={k} required/></label>)}
    <label>Price per unit (₹)<input name="price" type="number" min="0.01" max="999999.99" step="0.01" required/></label>
    <button className="btn green">Publish listing</button>{err&&<p role="alert">{err}</p>}</form>
}

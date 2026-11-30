import React from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter,Routes,Route,Navigate,Outlet} from 'react-router-dom'
import {AuthProvider,useAuth} from './auth'
import {Layout,AgriBrain,AgriBrainSite,AgriBrainLayout,Farms,Marketplace,Login,Register,GISMap,DiseaseAI,IoTDashboard} from './pages'
import {Board} from './board'
import {ServiceHome} from './services'
import {WorkerListing} from './listing-options'
import './board.css'
import {ReviewDesk,Privacy} from './trust'
import './styles.css'
import './community.css'
import {HiringPage} from './hiring'
import {AdminPanel} from './admin'
import {Orders} from './orders'
function Guard({children,roles}){const {user}=useAuth();if(!user)return <Navigate to="/login"/>;if(roles&&!roles.includes(user.role))return <main className="page"><h2>This section is not available for your account.</h2></main>;return children}
function App(){return <AuthProvider><BrowserRouter><Routes><Route element={<Layout/>}><Route path="/" element={<ServiceHome/>}/><Route path="/jobs" element={<Board/>}/></Route><Route path="/agribrain" element={<AgriBrainSite/>}/><Route element={<AgriBrainLayout/>}><Route path="/agribrain/gis" element={<Guard roles={['farmer']}><GISMap/></Guard>}/><Route path="/agribrain/disease-ai" element={<Guard roles={['farmer']}><DiseaseAI/></Guard>}/><Route path="/agribrain/iot" element={<Guard roles={['farmer']}><IoTDashboard/></Guard>}/><Route path="/agribrain/farms" element={<Guard roles={['farmer']}><Farms/></Guard>}/><Route path="/agribrain/marketplace" element={<Marketplace/>}/></Route><Route element={<Layout/>}><Route path="/gis" element={<Guard roles={['farmer']}><GISMap/></Guard>}/><Route path="/disease-ai" element={<Guard roles={['farmer']}><DiseaseAI/></Guard>}/><Route path="/iot" element={<Guard roles={['farmer']}><IoTDashboard/></Guard>}/><Route path="/worker-profile" element={<Guard roles={['worker']}><WorkerListing/></Guard>}/><Route path="/farms" element={<Guard roles={['farmer']}><Farms/></Guard>}/><Route path="/marketplace" element={<Marketplace/>}/><Route path="/applications" element={<Guard roles={['worker','customer']}><HiringPage/></Guard>}/><Route path="/orders" element={<Guard><Orders/></Guard>}/><Route path="/admin" element={<Guard roles={['admin']}><AdminPanel/></Guard>}/><Route path="/privacy" element={<Privacy/>}/><Route path="/review" element={<Guard roles={['reviewer']}><ReviewDesk/></Guard>}/><Route path="/login" element={<Login/>}/><Route path="/register" element={<Register/>}/></Route></Routes></BrowserRouter></AuthProvider>}
createRoot(document.getElementById('root')).render(<App/>)

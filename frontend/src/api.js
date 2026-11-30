import axios from 'axios'

const api = axios.create({baseURL: import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : window.location.origin)})
api.interceptors.request.use(config => {
  const token = sessionStorage.getItem('hm_session')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
api.interceptors.response.use(response => response, error => {
  const detail = error.response?.data?.detail
  if (Array.isArray(detail)) error.response.data.detail = detail.map(field => field.msg).join('. ')
  if (error.response?.status === 401 && error.config.headers.Authorization === `Bearer ${sessionStorage.getItem('hm_session')}`) {
    sessionStorage.removeItem('hm_session')
    window.dispatchEvent(new Event('hm-session-ended'))
  }
  return Promise.reject(error)
})
export default api

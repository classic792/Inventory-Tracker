import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
})

api.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token && config.url !== '/api/auth/login') {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(response => response, error => {
  const { config, response } = error
  const token = localStorage.getItem('token')
  const rejectedPin = ['/api/auth/verify-supervisor-pin', '/api/adjustments'].includes(config?.url) &&
    response?.data?.detail === 'Invalid supervisor PIN'

  // Ignore late failures from an earlier session.
  if (response?.status === 401 && !rejectedPin && token &&
      config?.headers?.Authorization === `Bearer ${token}`) {
    localStorage.removeItem('token')
    window.dispatchEvent(new Event('auth:unauthorized'))
  }
  return Promise.reject(error)
})

export default api

// Intercepteur axios global : injecte le JWT depuis localStorage
// sur toutes les requêtes vers l'API Flask (localhost:5000 / 127.0.0.1:5000).
import axios from 'axios';

axios.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  const url = config.url || '';
  const targetsBackend = url.includes('localhost:5000') || url.includes('127.0.0.1:5000');

  if (token && targetsBackend && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

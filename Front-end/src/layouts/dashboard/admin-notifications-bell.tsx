import { useState, useEffect, useCallback } from 'react';
import { Badge, Tooltip, IconButton } from '@mui/material';
import NotificationsIcon from '@mui/icons-material/Notifications';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';

const API_BASE = `http://${window.location.hostname}:5000`;

function authHeaders() {
  const token = localStorage.getItem('token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function AdminNotificationsBell() {
  const navigate = useNavigate();
  const [unreadCount, setUnreadCount] = useState(0);

  const fetchCount = useCallback(async () => {
    try {
      // Compter les annonces non lues via l'endpoint dédié
      const res = await axios.get(`${API_BASE}/api/announcements/unread-count`, {
        headers: authHeaders()
      });
      setUnreadCount(res.data?.unread_count || 0);
    } catch {
      // silencieux : la cloche ne doit pas casser le header
    }
  }, []);

  useEffect(() => {
    fetchCount();
    const interval = setInterval(fetchCount, 60000);
    return () => clearInterval(interval);
  }, [fetchCount]);

  // Rafraîchir le compteur au retour sur la page et quand une annonce est lue
  useEffect(() => {
    const refresh = () => fetchCount();
    window.addEventListener('focus', refresh);
    window.addEventListener('announcements:changed', refresh);
    return () => {
      window.removeEventListener('focus', refresh);
      window.removeEventListener('announcements:changed', refresh);
    };
  }, [fetchCount]);

  return (
    <Tooltip title="Notifications">
      <IconButton
        onClick={() => navigate('/app/annonces')}
        sx={{ color: 'text.primary', mr: 1 }}
        aria-label="Notifications"
      >
        <Badge badgeContent={unreadCount} color="error" max={99} invisible={unreadCount === 0}>
          <NotificationsIcon />
        </Badge>
      </IconButton>
    </Tooltip>
  );
}

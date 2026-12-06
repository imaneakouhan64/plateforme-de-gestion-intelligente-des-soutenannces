import { useState, useEffect, useCallback } from 'react';
import {
  Box,
  Card,
  CardContent,
  Typography,
  Chip,
  Divider,
  Alert,
  CircularProgress,
  Grid,
  IconButton,
  Tooltip,
} from '@mui/material';
import CampaignIcon from '@mui/icons-material/Campaign';
import DeleteIcon from '@mui/icons-material/Delete';
import { announcementsService } from '../../api/announcements';
import { PageHeader } from '../../components/PageHeader';
import { pageStyles } from '../../theme/pageStyles';

interface Announcement {
  id: number;
  title: string;
  content: string;
  target_role: string;
  published_at: string | null;
  published_by: string | null;
  is_read?: boolean;
  source?: string;
  system_type?: string | null;
}

const SYSTEM_TYPE_LABELS: Record<string, { label: string; color: 'warning' | 'info' | 'secondary' }> = {
  jury_absence: { label: 'Absence jury', color: 'warning' },
  jury_change: { label: 'Changement jury', color: 'info' },
  soutenance_postponed: { label: 'Soutenance reportée', color: 'secondary' },
};

export default function JuryNotifications() {
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchAnnouncements = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await announcementsService.list('jury');
      setAnnouncements(res.data || []);
    } catch {
      setError("Erreur lors du chargement des annonces");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAnnouncements();
  }, [fetchAnnouncements]);

  const markAnnouncementAsRead = async (id: number) => {
    try {
      await announcementsService.markAsRead(id);
      setAnnouncements((prev) => prev.map((a) => (a.id === id ? { ...a, is_read: true } : a)));
      window.dispatchEvent(new Event('announcements:changed'));
    } catch {
      // silencieux
    }
  };

  const dismissAnnouncement = async (id: number) => {
    try {
      await announcementsService.dismiss(id);
      setAnnouncements((prev) => prev.filter((a) => a.id !== id));
      window.dispatchEvent(new Event('announcements:changed'));
    } catch {
      // silencieux
    }
  };

  const fmtDate = (iso: string | null) =>
    iso ? new Date(iso).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' }) : '';

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', p: 6 }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box sx={{ p: 2 }}>
      <PageHeader
        icon={<CampaignIcon />}
        title="Annonces"
        subtitle="Les annonces de l'administration et du système qui vous concernent"
      />

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      <Card sx={pageStyles.card}>
        <CardContent>
          <Typography variant="h6" gutterBottom sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <CampaignIcon fontSize="small" />
            Annonces
            {announcements.some((a) => a.is_read === false) && (
              <Chip
                label={announcements.filter((a) => a.is_read === false).length}
                color="primary"
                size="small"
                sx={{ ml: 1 }}
              />
            )}
          </Typography>
          <Divider sx={{ mb: 2 }} />
          {announcements.length === 0 ? (
            <Alert severity="info">Aucune annonce pour le moment.</Alert>
          ) : (
            <Grid container spacing={2}>
              {announcements.map((a) => (
                <Grid size={{ xs: 12, md: 6 }} key={a.id}>
                  <Card
                    onClick={() => markAnnouncementAsRead(a.id)}
                    sx={{
                      borderRadius: 3,
                      cursor: 'pointer',
                      transition: 'all 0.3s ease-in-out',
                      border: a.is_read === false ? '2px solid #1976d2' : '1px solid #e0e0e0',
                      backgroundColor: a.is_read === false ? '#E3F2FD' : '#fff',
                      '&:hover': {
                        transform: 'translateY(-4px)',
                        boxShadow: '0 8px 16px rgba(0,0,0,0.1)',
                      },
                    }}
                  >
                    <CardContent>
                      <Box display="flex" alignItems="center" justifyContent="space-between" mb={1}>
                        <Box display="flex" alignItems="center" gap={1}>
                          <Typography fontWeight="bold" variant="h6">
                            {a.title}
                          </Typography>
                          {a.is_read === false && (
                            <Chip size="small" label="Nouveau" color="primary" />
                          )}
                          {a.source === 'system' && a.system_type && SYSTEM_TYPE_LABELS[a.system_type] && (
                            <Chip
                              size="small"
                              label={SYSTEM_TYPE_LABELS[a.system_type].label}
                              color={SYSTEM_TYPE_LABELS[a.system_type].color}
                              variant="filled"
                            />
                          )}
                        </Box>
                        <Tooltip title="Masquer cette annonce">
                          <IconButton
                            size="small"
                            onClick={(e) => {
                              e.stopPropagation();
                              dismissAnnouncement(a.id);
                            }}
                            sx={{ color: 'text.secondary', '&:hover': { color: 'error.main' } }}
                          >
                            <DeleteIcon fontSize="small" />
                          </IconButton>
                        </Tooltip>
                      </Box>
                      <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', mb: 2 }}>
                        {a.content}
                      </Typography>
                      <Typography variant="caption" color="text.secondary" display="block">
                        {fmtDate(a.published_at)}
                        {a.published_by ? ` — ${a.published_by}` : ''}
                      </Typography>
                    </CardContent>
                  </Card>
                </Grid>
              ))}
            </Grid>
          )}
        </CardContent>
      </Card>
    </Box>
  );
}

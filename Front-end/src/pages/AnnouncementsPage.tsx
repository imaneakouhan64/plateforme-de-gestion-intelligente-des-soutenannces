import { useState, useEffect } from 'react';
import {
  Box, Button, Card, CardContent, CardHeader, Dialog, DialogTitle, DialogContent,
  DialogActions, TextField, Typography, IconButton, Chip, Grid, MenuItem,
  CircularProgress, Alert, LinearProgress, Stack
} from '@mui/material';
import DeleteIcon from '@mui/icons-material/Delete';
import CampaignIcon from '@mui/icons-material/Campaign';
import EditIcon from '@mui/icons-material/Edit';
import CloudUploadIcon from '@mui/icons-material/CloudUpload';
import { announcementsService } from '../api/announcements';
import { PageHeader } from '../components/PageHeader';
import { pageStyles } from '../theme/pageStyles';
import { FILIERES, NIVEAUX } from '../constants/filieres';

interface Announcement {
  id: number;
  title: string;
  content: string;
  attachment: string | null;
  target_role: string;
  target_filiere?: string | null;
  target_niveau?: string | null;
  target_user_id?: number | null;
  is_active: boolean;
  published_at: string;
  published_by: string | null;
  is_read?: boolean;
  source?: string; // 'admin' ou 'system'
  system_type?: string | null; // 'jury_absence', 'jury_change', 'soutenance_postponed', 'soutenance_manual'
}

const SYSTEM_TYPE_LABELS: Record<string, { label: string; color: 'warning' | 'info' | 'secondary' }> = {
  jury_absence: { label: 'Absence jury', color: 'warning' },
  jury_change: { label: 'Changement jury', color: 'info' },
  soutenance_postponed: { label: 'Soutenance reportée', color: 'secondary' },
};

interface JuryMember {
  id: number;
  name: string;
  email: string;
}

export default function AnnouncementsPage() {
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Announcement | null>(null);
  const [saving, setSaving] = useState(false);
  const [filterRole, setFilterRole] = useState<string>('all');
  const [filterStatus, setFilterStatus] = useState<string>('all');
  const [filterRead, setFilterRead] = useState<string>('all');
  const [juryMembers, setJuryMembers] = useState<JuryMember[]>([]);

  const [formData, setFormData] = useState({
    title: '',
    content: '',
    target_role: 'all',
    target_filiere: '',
    target_niveau: '',
    target_user_id: '',
    is_active: true,
    file: null as File | null
  });

  const fetchAnnouncements = async () => {
    try {
      const res = await announcementsService.list();
      setAnnouncements(res.data);
    } catch (e: any) {
      setError(e?.response?.data?.error || 'Erreur chargement annonces');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnnouncements();
    // Charger les membres jury pour le ciblage
    announcementsService.listJuryMembers().then(res => setJuryMembers(res.data)).catch(() => {});
  }, []);

  const handleOpen = (ann?: Announcement) => {
    if (ann) {
      setEditing(ann);
      setFormData({
        title: ann.title,
        content: ann.content,
        target_role: ann.target_role,
        target_filiere: ann.target_filiere || '',
        target_niveau: ann.target_niveau || '',
        target_user_id: ann.target_user_id ? String(ann.target_user_id) : '',
        is_active: ann.is_active,
        file: null
      });
    } else {
      setEditing(null);
      setFormData({ title: '', content: '', target_role: 'all', target_filiere: '', target_niveau: '', target_user_id: '', is_active: true, file: null });
    }
    setOpen(true);
  };

  const handleSubmit = async () => {
    if (!formData.title || !formData.content) return;
    if (formData.content.trim().length < 20) {
      setError('Le contenu doit être clair et détaillé (minimum 20 caractères)');
      return;
    }
    setSaving(true);
    try {
      const data = new FormData();
      data.append('title', formData.title);
      data.append('content', formData.content);
      data.append('target_role', formData.target_role);
      const studentTarget = formData.target_role === 'student';
      data.append('target_filiere', studentTarget ? formData.target_filiere : '');
      data.append('target_niveau', studentTarget ? formData.target_niveau : '');
      data.append('target_user_id', formData.target_user_id || '');
      data.append('is_active', String(formData.is_active));
      if (formData.file) data.append('attachment', formData.file);

      if (editing) {
        await announcementsService.update(editing.id, data);
      } else {
        await announcementsService.create(data);
      }
      setOpen(false);
      fetchAnnouncements();
      window.dispatchEvent(new Event('announcements:changed'));
    } catch (e: any) {
      setError(e?.response?.data?.error || 'Erreur sauvegarde');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Supprimer cette annonce ?')) return;
    try {
      await announcementsService.delete(id);
      fetchAnnouncements();
      window.dispatchEvent(new Event('announcements:changed'));
    } catch (e: any) {
      setError(e?.response?.data?.error || 'Erreur suppression');
    }
  };

  const handleMarkAsRead = async (a: Announcement) => {
    if (a.is_read !== false) return;
    try {
      await announcementsService.markAsRead(a.id);
      setAnnouncements((prev) =>
        prev.map((item) => (item.id === a.id ? { ...item, is_read: true } : item))
      );
      window.dispatchEvent(new Event('announcements:changed'));
    } catch {
      // silencieux : le marquage est best-effort
    }
  };

  const filteredAnnouncements = announcements.filter((a) => {
    if (filterRole !== 'all' && a.target_role !== filterRole) return false;
    if (filterStatus === 'active' && !a.is_active) return false;
    if (filterStatus === 'inactive' && a.is_active) return false;
    if (filterRead === 'unread' && a.is_read !== false) return false;
    if (filterRead === 'read' && a.is_read === false) return false;
    return true;
  });

  if (loading) return <Box p={4}><CircularProgress /></Box>;

  return (
    <Box p={4}>
      <PageHeader
        icon={<CampaignIcon />}
        title="Annonces officielles"
        subtitle="Publiez et gérez les annonces pour les étudiants, jurys et enseignants"
        actions={
          <Button variant="contained" onClick={() => handleOpen()} sx={pageStyles.button}>
            + Nouvelle annonce
          </Button>
        }
      />

      {error && <Alert severity="error" sx={{ mb: 2, ...pageStyles.alert }}>{error}</Alert>}

      {/* Filtres */}
      <Box sx={{ mb: 3, display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'center' }}>
        <TextField
          select
          label="Rôle cible"
          size="small"
          value={filterRole}
          onChange={(e) => setFilterRole(e.target.value)}
          sx={{ minWidth: 150 }}
        >
          <MenuItem value="all">Tous les rôles</MenuItem>
          <MenuItem value="all">Tous</MenuItem>
          <MenuItem value="student">Étudiants</MenuItem>
          <MenuItem value="jury">Jurys</MenuItem>
          <MenuItem value="chef de filiere">Chefs de filière</MenuItem>
          <MenuItem value="admin">Admin</MenuItem>
        </TextField>
        <TextField
          select
          label="Statut"
          size="small"
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          sx={{ minWidth: 120 }}
        >
          <MenuItem value="all">Tous</MenuItem>
          <MenuItem value="active">Active</MenuItem>
          <MenuItem value="inactive">Inactive</MenuItem>
        </TextField>
        <TextField
          select
          label="Lecture"
          size="small"
          value={filterRead}
          onChange={(e) => setFilterRead(e.target.value)}
          sx={{ minWidth: 120 }}
        >
          <MenuItem value="all">Tous</MenuItem>
          <MenuItem value="unread">Non lues</MenuItem>
          <MenuItem value="read">Lues</MenuItem>
        </TextField>
        <Typography variant="body2" color="text.secondary">
          {filteredAnnouncements.length} annonce{filteredAnnouncements.length !== 1 ? 's' : ''}
        </Typography>
      </Box>

      <Grid container spacing={3}>
        {filteredAnnouncements.map((a) => (
          <Grid size={{ xs: 12, md: 6 }} key={a.id}>
            <Card
              onClick={() => handleMarkAsRead(a)}
              sx={{
                ...pageStyles.card,
                cursor: a.is_read === false ? 'pointer' : 'default',
                borderRadius: 3,
                transition: 'all 0.3s ease-in-out',
                ...(a.is_read === false && {
                  border: '2px solid #1976d2',
                  backgroundColor: '#E3F2FD',
                  '&:hover': { transform: 'translateY(-4px)', boxShadow: '0 8px 16px rgba(0,0,0,0.1)' },
                }),
              }}
            >
              <CardHeader
                title={
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    {a.title}
                    {a.is_read === false && (
                      <Chip size="small" label="Nouveau" color="primary" />
                    )}
                  </Box>
                }
                subheader={new Date(a.published_at).toLocaleDateString('fr-FR')}
                action={
                  <>
                    {a.source !== 'system' && (
                      <IconButton onClick={(e) => { e.stopPropagation(); handleOpen(a); }}><EditIcon /></IconButton>
                    )}
                    <IconButton onClick={(e) => { e.stopPropagation(); handleDelete(a.id); }}><DeleteIcon /></IconButton>
                  </>
                }
              />
              <CardContent>
                <Typography variant="body2" paragraph>{a.content}</Typography>
                {a.source === 'system' && (
                  <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
                    {a.system_type && SYSTEM_TYPE_LABELS[a.system_type]
                      ? `Envoyé par le système — ${SYSTEM_TYPE_LABELS[a.system_type].label}`
                      : 'Envoyé par le système'}
                  </Typography>
                )}
                <Box sx={{ mt: 2, display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                  <Chip label={a.target_role} size="small" color={a.target_role === 'all' ? 'primary' : 'default'} />
                  {a.source === 'system' && a.system_type && SYSTEM_TYPE_LABELS[a.system_type] && (
                    <Chip
                      label={SYSTEM_TYPE_LABELS[a.system_type].label}
                      size="small"
                      color={SYSTEM_TYPE_LABELS[a.system_type].color}
                      variant="filled"
                    />
                  )}
                  {a.source === 'system' && !a.system_type && (
                    <Chip label="Système" size="small" color="info" variant="outlined" />
                  )}
                  {a.target_filiere && <Chip label={`Filière: ${a.target_filiere}`} size="small" color="info" />}
                  {a.target_niveau && <Chip label={`Niveau: ${a.target_niveau}`} size="small" color="info" />}
                  {a.target_user_id && (
                    <Chip
                      label={`Ciblé: ${juryMembers.find(m => m.id === a.target_user_id)?.name || `User #${a.target_user_id}`}`}
                      size="small"
                      color="warning"
                    />
                  )}
                  <Chip label={a.is_active ? 'Active' : 'Inactive'} size="small" color={a.is_active ? 'success' : 'default'} />
                  {a.attachment && (
                    <Button
                      size="small"
                      href={announcementsService.downloadAttachment(a.id)}
                      target="_blank"
                      onClick={(e) => e.stopPropagation()}
                    >
                      Télécharger le PDF
                    </Button>
                  )}
                </Box>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      <Dialog open={open} onClose={() => setOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>{editing ? 'Modifier' : 'Nouvelle annonce'}</DialogTitle>
        <DialogContent>
          <TextField
            fullWidth label="Titre" margin="normal"
            value={formData.title}
            onChange={(e) => setFormData({ ...formData, title: e.target.value })}
          />
          <TextField
            fullWidth label="Contenu" multiline rows={4} margin="normal"
            value={formData.content}
            onChange={(e) => setFormData({ ...formData, content: e.target.value })}
            helperText="Rédigez un message clair et détaillé (min. 20 caractères). Précisez la date, le lieu, l'action attendue."
            error={formData.content.length > 0 && formData.content.trim().length < 20}
          />
          <TextField
            fullWidth select label="Cible" margin="normal"
            value={formData.target_role}
            onChange={(e) => setFormData({ ...formData, target_role: e.target.value, target_user_id: '' })}
          >
            <MenuItem value="all">Tous</MenuItem>
            <MenuItem value="student">Étudiants</MenuItem>
            <MenuItem value="jury">Jurys</MenuItem>
            <MenuItem value="chef de filiere">Chefs de filière</MenuItem>
          </TextField>

          {formData.target_role === 'jury' && juryMembers.length > 0 && (
            <TextField
              fullWidth select label="Membre jury spécifique (optionnel)" margin="normal"
              value={formData.target_user_id}
              onChange={(e) => setFormData({ ...formData, target_user_id: e.target.value })}
              helperText="Laisser vide pour envoyer à tous les jurys"
            >
              <MenuItem value="">Tous les jurys</MenuItem>
              {juryMembers.map((m) => (
                <MenuItem key={m.id} value={String(m.id)}>{m.name} ({m.email})</MenuItem>
              ))}
            </TextField>
          )}

          {formData.target_role === 'student' && (
            <>
              <TextField
                fullWidth select label="Filière (optionnel)" margin="normal"
                value={formData.target_filiere}
                onChange={(e) => setFormData({ ...formData, target_filiere: e.target.value })}
              >
                <MenuItem value="">Toutes les filières</MenuItem>
                {FILIERES.map((f) => (
                  <MenuItem key={f.value} value={f.value}>{f.label}</MenuItem>
                ))}
              </TextField>

              <TextField
                fullWidth select label="Niveau (optionnel)" margin="normal"
                value={formData.target_niveau}
                onChange={(e) => setFormData({ ...formData, target_niveau: e.target.value })}
              >
                <MenuItem value="">Tous les niveaux</MenuItem>
                {NIVEAUX.map((n) => (
                  <MenuItem key={n.value} value={n.value}>{n.label}</MenuItem>
                ))}
              </TextField>
            </>
          )}
          <Box sx={{ mt: 2 }}>
            <Button variant="outlined" component="label" startIcon={<CloudUploadIcon />}>
              {formData.file?.name || 'Choisir un PDF'}
              <input type="file" accept=".pdf" hidden onChange={(e) => setFormData({ ...formData, file: e.target.files?.[0] || null })} />
            </Button>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setOpen(false)}>Annuler</Button>
          <Button onClick={handleSubmit} disabled={saving}>
            {saving ? <CircularProgress size={20} /> : 'Enregistrer'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

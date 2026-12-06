import { useState, useEffect } from 'react';
import {
  Box, Card, CardContent, Typography, TextField, Button,
  Alert, CircularProgress, Divider, Avatar,
} from '@mui/material';
import PersonIcon from '@mui/icons-material/Person';
import SaveIcon from '@mui/icons-material/Save';
import { authFetch } from '../../utils/authFetch';
import { PageHeader } from '../../components/PageHeader';
import { pageStyles } from '../../theme/pageStyles';

const API_BASE = 'http://localhost:5000/api';

export default function JuryProfile() {
  const [form, setForm] = useState({ prenom: '', name: '', email: '', specialite: '', bio: '' });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const headers = () => ({ Authorization: `Bearer ${localStorage.getItem('token')}`, 'Content-Type': 'application/json' });

  useEffect(() => {
    authFetch(`${API_BASE}/jury/profile`, { headers: headers() })
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d) => setForm({ prenom: d.prenom || '', name: d.name || '', email: d.email || '', specialite: d.specialite || '', bio: d.bio || '' }))
      .catch(() => setError('Impossible de charger le profil'))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      const res = await authFetch(`${API_BASE}/jury/profile`, {
        method: 'PUT',
        headers: headers(),
        body: JSON.stringify({ prenom: form.prenom, name: form.name, specialite: form.specialite, bio: form.bio }),
      });
      if (!res.ok) throw new Error();
      setSuccess('Profil mis à jour avec succès');
      // Mettre à jour le nom affiché dans le layout
      const user = JSON.parse(localStorage.getItem('user') || '{}');
      localStorage.setItem('user', JSON.stringify({ ...user, prenom: form.prenom, name: form.name }));
    } catch {
      setError("Erreur lors de la mise à jour du profil");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <Box sx={{ display: 'flex', justifyContent: 'center', p: 6 }}><CircularProgress /></Box>;
  }

  return (
    <Box sx={{ p: 2, maxWidth: 720, mx: 'auto' }}>
      <PageHeader icon={<PersonIcon />} title="Mon profil" subtitle="Vos informations et votre domaine d'expertise" />

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {success && <Alert severity="success" sx={{ mb: 2 }}>{success}</Alert>}

      <Card sx={pageStyles.card}>
        <CardContent>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 3 }}>
            <Avatar sx={{ width: 56, height: 56, bgcolor: 'primary.main' }}>
              {(form.prenom?.[0] || '') + (form.name?.[0] || '')}
            </Avatar>
            <Box>
              <Typography variant="h6">{form.prenom} {form.name}</Typography>
              <Typography variant="body2" color="text.secondary">{form.email}</Typography>
            </Box>
          </Box>
          <Divider sx={{ mb: 3 }} />

          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
            <TextField label="Prénom" value={form.prenom} onChange={(e) => setForm({ ...form, prenom: e.target.value })} sx={{ flex: 1, minWidth: 200 }} />
            <TextField label="Nom" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} sx={{ flex: 1, minWidth: 200 }} />
          </Box>
          <TextField label="Email" value={form.email} disabled fullWidth sx={{ mt: 2 }} helperText="L'email ne peut pas être modifié" />
          <TextField
            label="Spécialité / Domaine d'expertise"
            value={form.specialite}
            onChange={(e) => setForm({ ...form, specialite: e.target.value })}
            fullWidth
            sx={{ mt: 2 }}
            helperText="Utilisée par le système pour vous affecter aux soutenances de votre domaine"
          />
          <TextField
            label="Bio"
            value={form.bio}
            onChange={(e) => setForm({ ...form, bio: e.target.value })}
            fullWidth
            multiline
            minRows={3}
            sx={{ mt: 2 }}
          />
          <Box sx={{ mt: 3, display: 'flex', justifyContent: 'flex-end' }}>
            <Button variant="contained" startIcon={<SaveIcon />} onClick={handleSave} disabled={saving}>
              {saving ? 'Enregistrement...' : 'Enregistrer'}
            </Button>
          </Box>
        </CardContent>
      </Card>
    </Box>
  );
}

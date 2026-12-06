import React, { useState, useEffect } from 'react';
import { Box, Paper, Typography, TextField, Button, Select, MenuItem, FormControl, InputLabel, CircularProgress, Alert, Table, TableHead, TableBody, TableRow, TableCell, Chip, Card, CardContent, Grid, Stack, Tabs, Tab } from '@mui/material';
import EventIcon from '@mui/icons-material/Event';
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome';
import { authFetch } from "../utils/authFetch";
import { pollTaskResult } from "../utils/asyncTask";
import { PageHeader } from "../components/PageHeader";
import { FILIERES, NIVEAUX, getFiliereLabel } from "../constants/filieres";

interface Soutenance {
  id: number;
  heure_debut: string;
  date_soutenance: string;
  salle: string;
  student: {
    name: string;
    cne: string;
    filiere: string;
    niveau: string;
  };
  teachers: { name: string }[];
  statut: string;
  student_present: boolean | null;
}

interface JuryMember {
  id: number;
  name: string;
  role_label?: string;
}

interface PlanningItem {
  id: number;
  student_id: number;
  etudiant_nom: string;
  titre: string;
  sujet: string;
  date: string;
  heure_debut: string;
  salle: string;
  salle_id: number;
  jury: JuryMember[];
  jury_approxime?: boolean;
}

interface GroupeFiliereNiveau {
  filiere: string;
  niveau: string;
  soutenances: Soutenance[];
}

const JURY_ROLE_LABELS = ['Encadrant pédagogique', 'Rapporteur', 'Examinateur'];

const SoutenancesPage: React.FC = () => {
  const [date, setDate] = useState('');
  const [filiere, setFiliere] = useState('');
  const [niveau, setNiveau] = useState('');
  const [loading, setLoading] = useState(false);
  const [soutenances, setSoutenances] = useState<Soutenance[]>([]);
  const [groupes, setGroupes] = useState<GroupeFiliereNiveau[]>([]);
  const [tabValue, setTabValue] = useState(0);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Résultat de la planification (jury attribué automatiquement, non modifiable)
  const [planning, setPlanning] = useState<PlanningItem[]>([]);
  const [niveauTouched, setNiveauTouched] = useState(false);
  const [filiereTouched, setFiliereTouched] = useState(false);
  const [dateTouched, setDateTouched] = useState(false);

  const API_BASE = 'http://localhost:5000';
  const niveauError = niveauTouched && !niveau;
  const filiereError = filiereTouched && !filiere;
  const dateError = dateTouched && !date;

  // Charger les soutenances existantes
  useEffect(() => {
    const fetchSoutenances = async () => {
      if (!date) return;
      try {
        let url = `${API_BASE}/api/soutenances?date=${date}`;
        if (filiere) url += `&filiere=${filiere}`;
        if (niveau) url += `&niveau=${niveau}`;

        const response = await authFetch(url);
        if (response.ok) {
          const data = await response.json();
          setSoutenances(data);
        }
      } catch (err) {
        console.error('Erreur:', err);
      }
    };
    fetchSoutenances();
  }, [date, filiere, niveau]);

  // Vue globale : toutes les soutenances groupées par filière + niveau
  useEffect(() => {
    const fetchGroupes = async () => {
      try {
        const res = await authFetch(`${API_BASE}/api/soutenances/by-filiere-niveau`);
        if (res.ok) setGroupes(await res.json());
      } catch (err) {
        console.error('Erreur vue globale:', err);
      }
    };
    fetchGroupes();
  }, []);

  const handleSmartSchedule = async () => {
    setDateTouched(true);
    setNiveauTouched(true);
    setFiliereTouched(true);
    if (!date || !niveau || !filiere) {
      setError('Veuillez sélectionner la date, le niveau ET la filière');
      return;
    }

    setLoading(true);
    setError(null);
    setMessage(null);

    try {
      const response = await authFetch(`${API_BASE}/api/soutenances/smart-schedule`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          date,
          niveau,
          start_time: '08:30',
          end_time: '18:30',
          duree_minutes: 15,
          nb_jurys: 3,
          filiere: filiere || null
        })
      });

      const ack = await response.json();

      // Planification en tâche de fond : on poll jusqu'au résultat
      let result = ack;
      if (ack?.task_id) {
        const taskResult = await pollTaskResult(ack.task_id, { timeoutMs: 5 * 60 * 1000 });
        const { http_status, ...rest } = taskResult || {};
        result = rest;
      }

      if (response.ok && result.success) {
        // Un seul message : succès uniquement si l'enregistrement a réussi
        setPlanning(result.soutenances || []);
        setMessage(`✅ Planning généré et enregistré : ${result.count} soutenance(s) avec jury automatique`);

        // Rechargement secondaire : ne doit JAMAIS écraser le message de succès
        try {
          let url = `${API_BASE}/api/soutenances?date=${date}`;
          if (filiere) url += `&filiere=${filiere}`;
          if (niveau) url += `&niveau=${niveau}`;
          const res = await authFetch(url);
          if (res.ok) setSoutenances(await res.json());
        } catch (reloadErr) {
          console.error('Rechargement des soutenances impossible:', reloadErr);
        }
      } else {
        setError(result.error || result.message || 'Le planning n\'a pas pu être enregistré. Réessayez.');
      }
    } catch (err: any) {
      // Erreur réseau / serveur : message clair, pas de faux succès
      console.error('Erreur planification:', err);
      setError('Le planning n\'a pas pu être enregistré. Réessayez.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box sx={{ p: 3 }}>
      <PageHeader
        icon={<EventIcon />}
        title="Planification Automatique des Soutenances"
        subtitle="Génération automatique du planning avec jury IA (compatibilité sujet/professeur)"
      />

      <Tabs value={tabValue} onChange={(e, v) => setTabValue(v)} sx={{ mb: 3 }}>
        <Tab label="Planification" />
        <Tab label="Vue globale" />
      </Tabs>

      {tabValue === 0 && (<>
      {/* Formulaire */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>Planification automatique</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Sélectionnez la <strong>date</strong>, le <strong>niveau</strong> et la <strong>filière</strong> — tous obligatoires pour un planning correct.
          Le système lit le sujet de soutenance de chaque étudiant, le compare avec la spécialité des professeurs,
          puis attribue le jury (Encadrant pédagogique, Rapporteur, Examinateur) et le créneau/salle sans conflit.
        </Typography>

        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap', alignItems: 'flex-start' }}>
          <TextField
            label="Date des soutenances *"
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
            onBlur={() => setDateTouched(true)}
            InputLabelProps={{ shrink: true }}
            error={dateError}
            helperText={dateError ? 'La date est obligatoire' : ''}
            required
          />

          <FormControl sx={{ minWidth: 200 }} error={niveauError}>
            <InputLabel>Niveau *</InputLabel>
            <Select
              value={niveau}
              onChange={(e) => { setNiveau(e.target.value); setNiveauTouched(true); }}
              onBlur={() => setNiveauTouched(true)}
              label="Niveau *"
            >
              {NIVEAUX.map(n => <MenuItem key={n.value} value={n.value}>{n.label}</MenuItem>)}
            </Select>
            {niveauError && (
              <Typography variant="caption" color="error" sx={{ mt: 0.5, ml: 1.5 }}>
                Le niveau est obligatoire
              </Typography>
            )}
          </FormControl>

          <FormControl sx={{ minWidth: 200 }} error={filiereError}>
            <InputLabel>Filière *</InputLabel>
            <Select
              value={filiere}
              onChange={(e) => { setFiliere(e.target.value); setFiliereTouched(true); }}
              onBlur={() => setFiliereTouched(true)}
              label="Filière *"
            >
              <MenuItem value="" disabled><em>Sélectionner une filière</em></MenuItem>
              {FILIERES.map(f => <MenuItem key={f.value} value={f.value}>{f.label}</MenuItem>)}
            </Select>
            {filiereError && (
              <Typography variant="caption" color="error" sx={{ mt: 0.5, ml: 1.5 }}>
                La filière est obligatoire
              </Typography>
            )}
          </FormControl>

          <Button
            variant="contained"
            onClick={handleSmartSchedule}
            disabled={loading || !date || !niveau || !filiere}
            startIcon={loading ? <CircularProgress size={20} /> : <AutoAwesomeIcon />}
            sx={{ minWidth: 200 }}
          >
            {loading ? 'Planification...' : 'Générer le planning'}
          </Button>
        </Box>

        {message && <Alert severity="success" sx={{ mt: 2 }}>{message}</Alert>}
        {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      </Paper>

      {/* Résultat de la planification — jury attribué automatiquement, non modifiable */}
      {planning.length > 0 && (
        <Paper sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" sx={{ mb: 2 }}>
            Planning généré ({planning.length} soutenance(s)) — jury attribué automatiquement par le système
          </Typography>

          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Étudiant</TableCell>
                <TableCell>Sujet de soutenance</TableCell>
                <TableCell>Date et heure</TableCell>
                <TableCell>Salle</TableCell>
                <TableCell>Encadrant pédagogique</TableCell>
                <TableCell>Rapporteur</TableCell>
                <TableCell>Examinateur</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {planning.map(item => (
                <TableRow key={item.id}>
                  <TableCell>
                    <Typography variant="body2" fontWeight="bold">{item.etudiant_nom}</Typography>
                  </TableCell>
                  <TableCell>
                    <Typography variant="body2" sx={{ maxWidth: 220 }}>{item.sujet || item.titre}</Typography>
                  </TableCell>
                  <TableCell>{item.date} {item.heure_debut}</TableCell>
                  <TableCell>{item.salle}</TableCell>
                  {item.jury.length === 0 ? (
                    <TableCell colSpan={3}>
                      <Typography variant="body2" color="text.secondary">—</Typography>
                    </TableCell>
                  ) : (
                    JURY_ROLE_LABELS.map((_, idx) => (
                      <TableCell key={idx}>
                        <Typography variant="body2">{item.jury[idx]?.name || '—'}</Typography>
                      </TableCell>
                    ))
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}

      {/* Planning du jour */}
      {soutenances.length > 0 && (
        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" gutterBottom>
            Planning du {date} ({soutenances.length} soutenances)
          </Typography>

          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Étudiant</TableCell>
                <TableCell>Date</TableCell>
                <TableCell>Heure</TableCell>
                <TableCell>Salle</TableCell>
                <TableCell>Jury</TableCell>
                <TableCell>Statut</TableCell>
                <TableCell>Présence</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {soutenances.map(s => (
                <TableRow key={s.id}>
                  <TableCell>
                    <Typography variant="body2" fontWeight="bold">{s.student.name}</Typography>
                    <Typography variant="caption">{s.student.cne}</Typography>
                  </TableCell>
                  <TableCell>{s.date_soutenance}</TableCell>
                  <TableCell>{s.heure_debut}</TableCell>
                  <TableCell>{s.salle}</TableCell>
                  <TableCell>
                    {s.teachers.map(t => t.name).join(', ')}
                  </TableCell>
                  <TableCell>
                    {(() => {
                      const labels: Record<string, { label: string; color: 'success' | 'info' | 'default' | 'warning' }> = {
                        planned: { label: 'Pas encore passée', color: 'info' },
                        done: { label: 'Passée', color: 'success' },
                        postponed: { label: 'Reportée', color: 'warning' },
                        cancelled: { label: 'Annulée', color: 'default' },
                      };
                      const st = labels[s.statut] || { label: s.statut, color: 'default' as const };
                      return <Chip label={st.label} color={st.color} size="small" />;
                    })()}
                  </TableCell>
                  <TableCell>
                    {s.student_present === true && <Chip label="Présent" color="success" size="small" />}
                    {s.student_present === false && <Chip label="Absent" color="error" size="small" />}
                    {s.student_present === null && <Chip label="—" size="small" variant="outlined" />}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Paper>
      )}

      </>)}

      {/* Vue globale : toutes les soutenances par filière + niveau */}
      {tabValue === 1 && (
      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" gutterBottom>
          Vue globale des soutenances ({groupes.reduce((n, g) => n + g.soutenances.length, 0)} au total)
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Toutes les soutenances planifiées, regroupées par filière et niveau.
        </Typography>

        {groupes.length === 0 ? (
          <Alert severity="info">Aucune soutenance planifiée pour le moment.</Alert>
        ) : (
          <Stack spacing={2}>
            {groupes.map((g) => {
              const niveauLabel = NIVEAUX.find(n => n.value === g.niveau)?.label || g.niveau;
              return (
                <Box key={`${g.filiere}-${g.niveau}`}>
                  <Box display="flex" alignItems="center" gap={1} mb={1}>
                    <Chip
                      label={`${getFiliereLabel(g.filiere) || g.filiere} — ${niveauLabel}`}
                      color="primary"
                      size="small"
                    />
                    <Chip label={`${g.soutenances.length} soutenance(s)`} size="small" variant="outlined" />
                  </Box>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>Étudiant</TableCell>
                        <TableCell>Date</TableCell>
                        <TableCell>Heure</TableCell>
                        <TableCell>Salle</TableCell>
                        <TableCell>Jury</TableCell>
                        <TableCell>Statut</TableCell>
                        <TableCell>Présence</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {g.soutenances.map(s => (
                        <TableRow key={s.id}>
                          <TableCell>
                            <Typography variant="body2" fontWeight="bold">{s.student.name}</Typography>
                            <Typography variant="caption">{s.student.cne}</Typography>
                          </TableCell>
                          <TableCell>{s.date_soutenance}</TableCell>
                          <TableCell>{s.heure_debut}</TableCell>
                          <TableCell>{s.salle || '—'}</TableCell>
                          <TableCell>{s.teachers.map(t => t.name).join(', ') || '—'}</TableCell>
                          <TableCell>
                            {(() => {
                              const labels: Record<string, { label: string; color: 'success' | 'info' | 'default' | 'warning' }> = {
                                planned: { label: 'Pas encore passée', color: 'info' },
                                done: { label: 'Passée', color: 'success' },
                                postponed: { label: 'Reportée', color: 'warning' },
                                cancelled: { label: 'Annulée', color: 'default' },
                              };
                              const st = labels[s.statut] || { label: s.statut, color: 'default' as const };
                              return <Chip label={st.label} color={st.color} size="small" />;
                            })()}
                          </TableCell>
                          <TableCell>
                            {s.student_present === true && <Chip label="Présent" color="success" size="small" />}
                            {s.student_present === false && <Chip label="Absent" color="error" size="small" />}
                            {s.student_present === null && <Chip label="—" size="small" variant="outlined" />}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </Box>
              );
            })}
          </Stack>
        )}
      </Paper>
      )}
    </Box>
  );
};

export default SoutenancesPage;

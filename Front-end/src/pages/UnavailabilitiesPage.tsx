import { useState, useEffect } from "react";
import {
  Box,
  Card,
  CardContent,
  Typography,
  TextField,
  Button,
  Table,
  TableHead,
  TableBody,
  TableRow,
  TableCell,
  IconButton,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Alert,
  Chip,
  Stack,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import EditIcon from "@mui/icons-material/Edit";
import EventBusyIcon from "@mui/icons-material/EventBusy";
import { authFetch } from "../utils/authFetch";
import { PageHeader } from "../components/PageHeader";
import { pageStyles } from "../theme/pageStyles";

interface Unavailability {
  id: number;
  teacher_id: number;
  teacher_name: string;
  date: string;
  heure_debut: string;
  heure_fin: string;
  motif: string;
}

interface Teacher {
  id: number;
  name: string;
}

const API_BASE = "http://localhost:5000/api";

export default function UnavailabilitiesPage() {
  const [unavailabilities, setUnavailabilities] = useState<Unavailability[]>([]);
  const [teachers, setTeachers] = useState<Teacher[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [deleteDialog, setDeleteDialog] = useState<{ open: boolean; id: number | null }>({ open: false, id: null });
  const [currentUser, setCurrentUser] = useState<{ id: number; role: string } | null>(null);
  const [conflictWarning, setConflictWarning] = useState<string | null>(null);

  // Form state
  const [formData, setFormData] = useState({
    teacher_id: "",
    date: "",
    heure_debut: "",
    heure_fin: "",
    motif: "",
  });

  useEffect(() => {
    const user = JSON.parse(localStorage.getItem('user') || '{}');
    setCurrentUser(user);
    if (['admin', 'teacher', 'jury', 'chef de filiere', 'chef'].includes(user.role)) {
      fetchUnavailabilities();
      fetchTeachers();
    }
  }, []);

  const fetchUnavailabilities = async () => {
    try {
      const response = await authFetch(`${API_BASE}/availability/`);
      if (response.ok) {
        const data = await response.json();
        setUnavailabilities(data);
      }
    } catch (err) {
      setError("Erreur lors du chargement des indisponibilités");
    }
  };

  const fetchTeachers = async () => {
    try {
      const response = await authFetch(`${API_BASE}/jurys/teachers/available`);
      if (response.ok) {
        const data = await response.json();
        setTeachers(data);
      }
    } catch (err) {
      console.error("Erreur lors du chargement des enseignants");
    }
  };

  const handleCreate = async () => {
    if (!formData.date || !formData.heure_debut || !formData.heure_fin) {
      setError("Tous les champs obligatoires doivent être remplis (date et heures)");
      return;
    }
    // Validation : la fin doit être après le début
    if (formData.heure_fin <= formData.heure_debut) {
      setError("L'heure de fin doit être postérieure à l'heure de début");
      return;
    }
    // Validation : interdit dans le passé
    const today = new Date().toISOString().split('T')[0];
    if (formData.date < today) {
      setError("Impossible de déclarer une indisponibilité dans le passé");
      return;
    }

    setLoading(true);
    setError(null);
    setSuccess(null);
    setConflictWarning(null);

    try {
      const isEditing = editingId !== null;
      const url = isEditing ? `${API_BASE}/availability/${editingId}` : `${API_BASE}/availability/`;
      const method = isEditing ? "PUT" : "POST";

      const response = await authFetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          teacher_id: currentUser?.id,
          date: formData.date,
          heure_debut: formData.heure_debut,
          heure_fin: formData.heure_fin,
          motif: formData.motif,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        if (data.has_conflict) {
          setConflictWarning("Vous avez une soutenance à cette heure, l'administration sera prévenue.");
        }
        setSuccess(data.message || (isEditing ? "Indisponibilité modifiée avec succès" : "Indisponibilité créée avec succès"));
        setDialogOpen(false);
        setEditingId(null);
        setFormData({ teacher_id: "", date: "", heure_debut: "", heure_fin: "", motif: "" });
        fetchUnavailabilities();
      } else {
        const data = await response.json();
        setError(data.error || "Erreur lors de l'opération");
      }
    } catch (err) {
      setError("Erreur lors de l'opération");
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteDialog.id) return;

    try {
      const response = await authFetch(`${API_BASE}/availability/${deleteDialog.id}`, {
        method: "DELETE",
      });

      if (response.ok) {
        setSuccess("Indisponibilité supprimée avec succès");
        fetchUnavailabilities();
      } else {
        setError("Erreur lors de la suppression");
      }
    } catch (err) {
      setError("Erreur lors de la suppression");
    } finally {
      setDeleteDialog({ open: false, id: null });
    }
  };

  const handleEdit = (unav: Unavailability) => {
    setEditingId(unav.id);
    setFormData({
      teacher_id: unav.teacher_id.toString(),
      date: unav.date,
      heure_debut: unav.heure_debut,
      heure_fin: unav.heure_fin,
      motif: unav.motif,
    });
    setDialogOpen(true);
  };

  return (
    <Box sx={{ p: 3 }}>
      <PageHeader
        icon={<EventBusyIcon />}
        title="Indisponibilités"
        subtitle={currentUser?.role === 'admin' ? "Statistiques des disponibilités des jurys" : "Déclarez vos indisponibilités pour les soutenances"}
      />

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {success && <Alert severity="success" sx={{ mb: 2 }}>{success}</Alert>}
      {conflictWarning && <Alert severity="warning" sx={{ mb: 2 }}>{conflictWarning}</Alert>}

      {currentUser?.role === 'admin' ? (
        <>
          <Card sx={{ ...pageStyles.card, mb: 2 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Statistiques des jurys</Typography>
              <Typography variant="body2" color="text.secondary">
                {unavailabilities.length} indisponibilités déclarées sur {teachers.length} jurys
              </Typography>
            </CardContent>
          </Card>

          <Card sx={pageStyles.card}>
            <CardContent>
              <Typography variant="h6" gutterBottom>Toutes les indisponibilités</Typography>
              {unavailabilities.length === 0 ? (
                <Alert severity="info">Aucune indisponibilité déclarée</Alert>
              ) : (
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableCell>Membre du jury</TableCell>
                      <TableCell>Date</TableCell>
                      <TableCell>Heure début</TableCell>
                      <TableCell>Heure fin</TableCell>
                      <TableCell>Raison de l'absence</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {unavailabilities.map((unav) => (
                      <TableRow key={unav.id}>
                        <TableCell>{unav.teacher_name || `#${unav.teacher_id}`}</TableCell>
                        <TableCell>{new Date(unav.date).toLocaleDateString()}</TableCell>
                        <TableCell>{unav.heure_debut}</TableCell>
                        <TableCell>{unav.heure_fin}</TableCell>
                        <TableCell>{unav.motif || "-"}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </>
      ) : (
        <>
        <Alert severity="info" sx={{ mb: 2 }}>
          Déclarez vos absences : le système ne vous affectera aucune soutenance pendant ces créneaux.
        </Alert>
        <Card sx={pageStyles.card}>
          <CardContent>
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
              <Typography variant="h6">Mes indisponibilités</Typography>
              <Button
                variant="contained"
                startIcon={<AddIcon />}
                onClick={() => setDialogOpen(true)}
              >
                Ajouter
              </Button>
            </Box>

            {unavailabilities.length === 0 ? (
              <Alert severity="info">Aucune indisponibilité déclarée</Alert>
            ) : (
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>Date</TableCell>
                    <TableCell>Heure début</TableCell>
                    <TableCell>Heure fin</TableCell>
                    <TableCell>Raison de l'absence</TableCell>
                    <TableCell>Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {unavailabilities.map((unav) => (
                    <TableRow key={unav.id}>
                      <TableCell>{new Date(unav.date).toLocaleDateString()}</TableCell>
                      <TableCell>{unav.heure_debut}</TableCell>
                      <TableCell>{unav.heure_fin}</TableCell>
                      <TableCell>{unav.motif || "-"}</TableCell>
                      <TableCell>
                        <Stack direction="row" spacing={1}>
                          <IconButton
                            color="primary"
                            onClick={() => handleEdit(unav)}
                          >
                            <EditIcon />
                          </IconButton>
                          <IconButton
                            color="error"
                            onClick={() => setDeleteDialog({ open: true, id: unav.id })}
                          >
                            <DeleteIcon />
                          </IconButton>
                        </Stack>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
        </>
      )}

      {/* Create/Edit Dialog */}
      <Dialog open={dialogOpen} onClose={() => { setDialogOpen(false); setEditingId(null); }} maxWidth="sm" fullWidth>
        <DialogTitle>{editingId ? "Modifier l'indisponibilité" : "Ajouter une indisponibilité"}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField
              label="Date"
              type="date"
              value={formData.date}
              onChange={(e) => setFormData({ ...formData, date: e.target.value })}
              InputLabelProps={{ shrink: true }}
              fullWidth
            />

            <Box display="flex" gap={2}>
              <TextField
                label="Heure début"
                type="time"
                value={formData.heure_debut}
                onChange={(e) => setFormData({ ...formData, heure_debut: e.target.value })}
                InputLabelProps={{ shrink: true }}
                fullWidth
              />
              <TextField
                label="Heure fin"
                type="time"
                value={formData.heure_fin}
                onChange={(e) => setFormData({ ...formData, heure_fin: e.target.value })}
                InputLabelProps={{ shrink: true }}
                fullWidth
              />
            </Box>

            <TextField
              label="Raison de l'absence"
              placeholder="Votre raison de l'absence"
              value={formData.motif}
              onChange={(e) => setFormData({ ...formData, motif: e.target.value })}
              fullWidth
              multiline
              minRows={2}
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDialogOpen(false)}>Annuler</Button>
          <Button onClick={handleCreate} variant="contained" disabled={loading}>
            {loading ? "Création..." : "Créer"}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Delete Dialog */}
      <Dialog open={deleteDialog.open} onClose={() => setDeleteDialog({ open: false, id: null })}>
        <DialogTitle>Confirmer la suppression</DialogTitle>
        <DialogContent>
          <Typography>Êtes-vous sûr de vouloir supprimer cette indisponibilité ?</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteDialog({ open: false, id: null })}>Annuler</Button>
          <Button onClick={handleDelete} color="error" variant="contained">
            Supprimer
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

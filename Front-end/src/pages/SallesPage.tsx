import { useState, useEffect, useMemo } from "react";
import {
  Box,
  Card,
  CardContent,
  Typography,
  TextField,
  Button,
  Alert,
  Grid,
  CircularProgress,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  FormControlLabel,
  Checkbox,
  List,
  ListItem,
  ListItemText,
  IconButton,
  Tooltip,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
} from "@mui/material";
import { authFetch } from "../utils/authFetch";
import { PageHeader } from "../components/PageHeader";
import { pageStyles } from "../theme/pageStyles";
import MeetingRoomIcon from "@mui/icons-material/MeetingRoom";
import DeleteIcon from "@mui/icons-material/Delete";
import BlockIcon from "@mui/icons-material/Block";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import LockClockIcon from "@mui/icons-material/LockClock";
import LockOpenIcon from "@mui/icons-material/LockOpen";

interface OccupiedDate {
  date: string;
  heure_debut: string | null;
  duree_minutes: number | null;
  statut: string;
  etudiant: string | null;
  filiere?: string | null;
  niveau?: string | null;
}

interface UnavailableDate {
  id: number;
  date: string | null;
  motif: string | null;
}

interface Salle {
  id: number;
  name: string;
  status?: "available" | "occupied" | "unavailable";
  status_reason?: string | null;
  checked_date?: string;
  occupied_dates?: OccupiedDate[];
  unavailable_dates?: UnavailableDate[];
  is_permanently_unavailable?: boolean;
}

type StatusFilter = "all" | "available" | "unavailable";

const STATUS_COLORS = {
  available: { bg: "#E6F4EA", fg: "#1B5E20" },
  occupied: { bg: "#FFF1DC", fg: "#8A4B00" },
  unavailable: { bg: "#3D4450", fg: "#FFFFFF" },
} as const;

const todayISO = () => new Date().toISOString().slice(0, 10);

const formatDate = (iso: string | null) => {
  if (!iso) return "Permanent";
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
};

const formatShortDate = (iso: string | null) => {
  if (!iso) return "Permanent";
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short" });
};

export default function SallesPage() {
  const [salles, setSalles] = useState<Salle[]>([]);
  const [newSalle, setNewSalle] = useState("");
  const [newSalleStatus, setNewSalleStatus] = useState<"available" | "unavailable">("available");
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [selectedDate, setSelectedDate] = useState<string>(todayISO());
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [makingAvailableId, setMakingAvailableId] = useState<number | null>(null);

  // Dialog d'indisponibilité
  const [blockDialogOpen, setBlockDialogOpen] = useState(false);
  const [blockSalle, setBlockSalle] = useState<Salle | null>(null);
  const [blockDate, setBlockDate] = useState<string>(todayISO());
  const [blockPermanent, setBlockPermanent] = useState(false);
  const [blockMotif, setBlockMotif] = useState("");
  const [blockSaving, setBlockSaving] = useState(false);

  const API_BASE = "http://localhost:5000";

  const fetchSalles = async (date?: string) => {
    try {
      setLoading(true);
      const d = date ?? selectedDate;
      const res = await authFetch(`${API_BASE}/api/salles/?date=${d}`);
      const data: Salle[] = await res.json();

      // Filtrer par terme de recherche
      if (searchTerm) {
        const filtered = data.filter(s =>
          s.name.toLowerCase().includes(searchTerm.toLowerCase())
        );
        setSalles(filtered);
      } else {
        setSalles(data);
      }
    } catch (fetchError) {
      console.error("Erreur lors de la récupération des salles:", fetchError);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSalles();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDate, searchTerm]);

  const handleDateChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const d = e.target.value;
    setSelectedDate(d);
    if (d) fetchSalles(d);
  };

  const handleAddSalle = async () => {
    if (!newSalle.trim()) return;

    try {
      setError(null);
      setSuccess(null);

      const res = await authFetch(`${API_BASE}/api/salles/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newSalle,
          available: newSalleStatus === "available",
        }),
      });

      const data = await res.json();

      if (res.ok) {
        setNewSalle("");
        setNewSalleStatus("available");
        setSuccess("Salle ajoutée avec succès!");
        fetchSalles();
      } else {
        setError(data.error || "Erreur lors de l'ajout");
      }
    } catch (addError) {
      console.error("Erreur lors de l'ajout de la salle:", addError);
      setError("Erreur de connexion au serveur");
    }
  };

  const handleDeleteSalle = async (salleId: number) => {
    if (!window.confirm("Êtes-vous sûr de vouloir supprimer cette salle ? Cette action est irréversible.")) {
      return;
    }

    try {
      setDeletingId(salleId);
      setError(null);
      setSuccess(null);

      const res = await authFetch(`${API_BASE}/api/salles/${salleId}`, {
        method: "DELETE",
      });

      const data = await res.json();

      if (res.ok) {
        setSuccess("Salle supprimée avec succès!");
        setSalles(salles.filter(s => s.id !== salleId));
      } else {
        setError(data.error || "Erreur lors de la suppression");
      }
    } catch (deleteError) {
      console.error("Erreur lors de la suppression:", deleteError);
      setError("Erreur de connexion au serveur");
    } finally {
      setDeletingId(null);
    }
  };

  const openBlockDialog = (salle: Salle) => {
    setBlockSalle(salle);
    setBlockDate(selectedDate || todayISO());
    setBlockPermanent(false);
    setBlockMotif("");
    setBlockDialogOpen(true);
  };

  const handleDeclareIndisponibilite = async () => {
    if (!blockSalle) return;
    try {
      setBlockSaving(true);
      setError(null);
      const res = await authFetch(`${API_BASE}/api/salles/${blockSalle.id}/indisponibilites`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          date: blockPermanent ? null : blockDate,
          motif: blockMotif.trim() || null,
        }),
      });
      const data = await res.json();
      if (res.ok) {
        setSuccess(`Indisponibilité déclarée pour ${blockSalle.name}`);
        setBlockDialogOpen(false);
        fetchSalles();
      } else {
        setError(data.error || "Erreur lors de la déclaration");
      }
    } catch (e) {
      console.error(e);
      setError("Erreur de connexion au serveur");
    } finally {
      setBlockSaving(false);
    }
  };

  // « Rendre disponible » : supprime tous les blocages déclarés de la salle
  const handleMakeAvailable = async (salle: Salle) => {
    const blockages = salle.unavailable_dates ?? [];
    if (blockages.length === 0) return;
    if (!window.confirm(`Rendre ${salle.name} disponible ? Toutes ses indisponibilités déclarées seront supprimées.`)) {
      return;
    }
    try {
      setMakingAvailableId(salle.id);
      setError(null);
      setSuccess(null);
      for (const b of blockages) {
        const res = await authFetch(`${API_BASE}/api/salles/indisponibilites/${b.id}`, { method: "DELETE" });
        if (!res.ok) {
          const data = await res.json().catch(() => ({}));
          setError(data.error || "Erreur lors de la suppression d'une indisponibilité");
          break;
        }
      }
      setSuccess(`${salle.name} est de nouveau disponible`);
      fetchSalles();
    } catch (e) {
      console.error(e);
      setError("Erreur de connexion au serveur");
    } finally {
      setMakingAvailableId(null);
    }
  };

  const handleRemoveIndisponibilite = async (blockageId: number) => {
    try {
      setError(null);
      const res = await authFetch(`${API_BASE}/api/salles/indisponibilites/${blockageId}`, {
        method: "DELETE",
      });
      const data = await res.json();
      if (res.ok) {
        setSuccess("Indisponibilité supprimée");
        fetchSalles();
      } else {
        setError(data.error || "Erreur lors de la suppression");
      }
    } catch (e) {
      console.error(e);
      setError("Erreur de connexion au serveur");
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleAddSalle();
    }
  };

  // Compteurs réels par statut
  const counts = useMemo(() => ({
    all: salles.length,
    available: salles.filter(s => s.status === "available").length,
    unavailable: salles.filter(s => s.status === "unavailable").length,
  }), [salles]);

  const filteredSalles = useMemo(() =>
    statusFilter === "all" ? salles : salles.filter(s => s.status === statusFilter),
    [salles, statusFilter]
  );

  const statusBanner = (salle: Salle) => {
    const status = salle.status ?? "available";
    const colors = STATUS_COLORS[status];
    const isUnavailableCard = salle.is_permanently_unavailable || salle.unavailable_dates?.some(u => !u.date);

    if (status === "unavailable") {
      const motif = isUnavailableCard
        ? (salle.unavailable_dates?.find(u => !u.date)?.motif ?? salle.status_reason)
        : salle.status_reason;
      return (
        <Box sx={{ bgcolor: colors.bg, color: colors.fg, px: 2, py: 1.25, display: "flex", alignItems: "center", gap: 1.25 }}>
          <BlockIcon fontSize="small" aria-hidden="true" />
          <Box>
            <Typography variant="subtitle2" fontWeight={700}>Indisponible</Typography>
            <Typography variant="caption" sx={{ display: "block", lineHeight: 1.3 }}>
              Fermée aux soutenances : ne peut pas être affectée.{motif ? ` ${motif}` : ""}
            </Typography>
          </Box>
        </Box>
      );
    }

    return (
      <Box sx={{ bgcolor: colors.bg, color: colors.fg, px: 2, py: 1.25, display: "flex", alignItems: "center", gap: 1.25 }}>
        <CheckCircleIcon fontSize="small" aria-hidden="true" />
        <Box>
          <Typography variant="subtitle2" fontWeight={700}>Disponible</Typography>
          <Typography variant="caption" sx={{ display: "block", lineHeight: 1.3 }}>
            Libre : peut être affectée aux soutenances.
          </Typography>
        </Box>
      </Box>
    );
  };

  useEffect(() => {
    if (error || success) {
      const timer = setTimeout(() => {
        setError(null);
        setSuccess(null);
      }, 5000);

      return () => clearTimeout(timer);
    }
    return undefined;
  }, [error, success]);

  const filterDefs: { key: StatusFilter; label: string; count: number; color: string; activeBg: string; activeColor: string }[] = [
    { key: "all", label: "Toutes", count: counts.all, color: "#455A64", activeBg: "#455A64", activeColor: "#fff" },
    { key: "available", label: "Disponibles", count: counts.available, color: STATUS_COLORS.available.fg, activeBg: STATUS_COLORS.available.fg, activeColor: "#fff" },
    { key: "unavailable", label: "Indisponibles", count: counts.unavailable, color: "#3D4450", activeBg: "#3D4450", activeColor: "#fff" },
  ];

  return (
    <Box>
      <PageHeader
        icon={<MeetingRoomIcon />}
        title="Gestion des Salles"
        subtitle="Administrez les salles de soutenance et leur disponibilité"
      />

      {error && (
        <Alert severity="error" sx={{ mb: 2, ...pageStyles.alert }}>
          {error}
        </Alert>
      )}

      {success && (
        <Alert severity="success" sx={{ mb: 2, ...pageStyles.alert }}>
          {success}
        </Alert>
      )}

      <Card sx={{ ...pageStyles.card, mb: 3 }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Ajouter une salle
          </Typography>
          <Box display="flex" gap={2} alignItems="center">
            <TextField
              placeholder="Nom de la nouvelle salle"
              value={newSalle}
              onChange={(e) => setNewSalle(e.target.value)}
              onKeyPress={handleKeyPress}
              disabled={loading}
              fullWidth
            />
            <FormControl sx={{ minWidth: 150 }}>
              <InputLabel>Statut initial</InputLabel>
              <Select
                value={newSalleStatus}
                label="Statut initial"
                onChange={(e) => setNewSalleStatus(e.target.value as "available" | "unavailable")}
                disabled={loading}
              >
                <MenuItem value="available">Disponible</MenuItem>
                <MenuItem value="unavailable">Indisponible</MenuItem>
              </Select>
            </FormControl>
            <Button
              variant="contained"
              onClick={handleAddSalle}
              disabled={!newSalle.trim() || loading}
              sx={pageStyles.button}
            >
              {loading ? <CircularProgress size={24} /> : "Ajouter"}
            </Button>
          </Box>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
            Appuyez sur Entrée pour ajouter rapidement
          </Typography>
        </CardContent>
      </Card>

      <Card sx={{ ...pageStyles.card, mb: 3 }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Recherche et vérification
          </Typography>
          <Box display="flex" gap={2} alignItems="center" flexWrap="wrap">
            <FormControl sx={{ minWidth: 240 }}>
              <InputLabel>Salle</InputLabel>
              <Select
                value={searchTerm}
                label="Salle"
                onChange={(e) => setSearchTerm(e.target.value)}
                disabled={loading}
              >
                <MenuItem value="">Toutes les salles</MenuItem>
                {salles.map((s) => (
                  <MenuItem key={s.id} value={s.name}>
                    {s.name}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            <TextField
              label="Date à vérifier"
              type="date"
              value={selectedDate}
              onChange={handleDateChange}
              InputLabelProps={{ shrink: true }}
              sx={{ minWidth: 200 }}
            />
            <Typography variant="body2" color="text.secondary">
              Le statut de chaque salle est calculé pour la date sélectionnée.
            </Typography>
          </Box>
        </CardContent>
      </Card>

      {/* Filtres pilules avec compteurs */}
      <Box display="flex" gap={1.5} flexWrap="wrap" mb={2}>
        {filterDefs.map(f => {
          const active = statusFilter === f.key;
          return (
            <Button
              key={f.key}
              variant={active ? "contained" : "outlined"}
              onClick={() => setStatusFilter(f.key)}
              sx={{
                borderRadius: 999,
                textTransform: "none",
                fontWeight: 600,
                minHeight: 44,
                px: 2.5,
                borderColor: f.color,
                color: active ? f.activeColor : f.color,
                bgcolor: active ? f.activeBg : "transparent",
                "&:hover": { borderColor: f.color, bgcolor: active ? f.activeBg : `${f.color}14` },
              }}
            >
              {f.label} ({f.count})
            </Button>
          );
        })}
      </Box>

      <Typography variant="h6" gutterBottom>
        Liste des Salles ({filteredSalles.length})
      </Typography>

      {loading ? (
        <Box display="flex" justifyContent="center" py={4}>
          <CircularProgress />
        </Box>
      ) : filteredSalles.length === 0 ? (
        <Card sx={pageStyles.card}>
          <CardContent>
            <Typography color="text.secondary" textAlign="center">
              {salles.length === 0
                ? "Aucune salle disponible. Ajoutez votre première salle !"
                : "Aucune salle dans cette catégorie."}
            </Typography>
          </CardContent>
        </Card>
      ) : (
        <Grid container spacing={2}>
          {filteredSalles.map((salle) => {
            const isDeleting = deletingId === salle.id;
            const isUnavailable = salle.status === "unavailable";
            return (
              <Grid size={{ xs: 12, sm: 6, md: 4 }} key={salle.id}>
                <Card
                  sx={{
                    ...pageStyles.card,
                    height: "100%",
                    display: "flex",
                    flexDirection: "column",
                    ...(isUnavailable ? {
                      bgcolor: "#E9ECEF",
                      border: "2px dashed #9AA0A6",
                    } : {}),
                  }}
                >
                  {/* Bandeau d'état pleine largeur */}
                  {statusBanner(salle)}

                  <CardContent sx={{ flex: 1, display: "flex", flexDirection: "column" }}>
                    <Typography variant="h6" sx={{ mb: 1 }}>
                      {salle.name}
                    </Typography>

                    {isUnavailable && (
                      <Box sx={{ mb: 1 }}>
                        {(salle.unavailable_dates ?? []).length > 0 && (
                          <Typography variant="body2" color="text.secondary">
                            {salle.unavailable_dates!.some(u => !u.date)
                              ? "Fermeture en permanence"
                              : `${salle.unavailable_dates!.length} date(s) bloquée(s)`}
                            {(salle.unavailable_dates ?? []).map(u => u.motif).filter(Boolean).length > 0 && (
                              <> — {(salle.unavailable_dates ?? []).map(u => u.motif).filter(Boolean).join(" ; ")}</>
                            )}
                          </Typography>
                        )}
                      </Box>
                    )}

                    {salle.status === "available" && (salle.unavailable_dates ?? []).length > 0 && (
                      <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                        {(salle.unavailable_dates ?? []).length} indisponibilité(s) déclarée(s) sur d'autres dates
                      </Typography>
                    )}

                    {/* Boutons alignés en bas */}
                    <Box sx={{ mt: "auto", pt: 2, display: "flex", flexDirection: "column", gap: 1 }}>
                      {isUnavailable ? (
                        <Button
                          variant="contained"
                          size="medium"
                          startIcon={<LockOpenIcon />}
                          onClick={() => handleMakeAvailable(salle)}
                          disabled={makingAvailableId === salle.id || isDeleting}
                          sx={{
                            bgcolor: "#1B5E20",
                            color: "#fff",
                            minHeight: 44,
                            textTransform: "none",
                            fontWeight: 600,
                            "&:hover": { bgcolor: "#155A1A" },
                          }}
                        >
                          {makingAvailableId === salle.id ? "Réouverture..." : "Rendre disponible"}
                        </Button>
                      ) : (
                        <Button
                          variant="outlined"
                          size="medium"
                          startIcon={<LockClockIcon />}
                          onClick={() => openBlockDialog(salle)}
                          disabled={isDeleting}
                          sx={{
                            borderColor: "#9AA0A6",
                            color: "#3D4450",
                            minHeight: 44,
                            textTransform: "none",
                            fontWeight: 600,
                            "&:hover": { borderColor: "#3D4450", bgcolor: "#F1F3F4" },
                          }}
                        >
                          Rendre indisponible
                        </Button>
                      )}
                      <Button
                        variant="outlined"
                        size="medium"
                        startIcon={<DeleteIcon />}
                        onClick={() => handleDeleteSalle(salle.id)}
                        disabled={isDeleting}
                        sx={{
                          borderColor: "#B3261E",
                          color: "#B3261E",
                          minHeight: 44,
                          textTransform: "none",
                          fontWeight: 600,
                          "&:hover": { borderColor: "#B3261E", bgcolor: "#FDECEA" },
                        }}
                      >
                        {isDeleting ? "Suppression..." : "Supprimer"}
                      </Button>
                    </Box>
                  </CardContent>
                </Card>
              </Grid>
            );
          })}
        </Grid>
      )}

      <Dialog open={blockDialogOpen} onClose={() => setBlockDialogOpen(false)} maxWidth="xs" fullWidth>
        <DialogTitle>
          Rendre {blockSalle?.name} indisponible
        </DialogTitle>
        <DialogContent>
          <Box display="flex" flexDirection="column" gap={2} mt={1}>
            <FormControlLabel
              control={
                <Checkbox
                  checked={blockPermanent}
                  onChange={(e) => setBlockPermanent(e.target.checked)}
                />
              }
              label="Indisponible en permanence"
            />
            {!blockPermanent && (
              <TextField
                label="Date d'indisponibilité"
                type="date"
                value={blockDate}
                onChange={(e) => setBlockDate(e.target.value)}
                InputLabelProps={{ shrink: true }}
                fullWidth
              />
            )}
            <TextField
              label="Motif (optionnel)"
              value={blockMotif}
              onChange={(e) => setBlockMotif(e.target.value)}
              fullWidth
              placeholder="Ex: maintenance, examen, événement..."
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setBlockDialogOpen(false)}>Annuler</Button>
          <Button
            variant="contained"
            onClick={handleDeclareIndisponibilite}
            disabled={blockSaving || (!blockPermanent && !blockDate)}
            sx={{ bgcolor: "#3D4450", "&:hover": { bgcolor: "#2A2F36" } }}
          >
            {blockSaving ? <CircularProgress size={20} /> : "Déclarer"}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

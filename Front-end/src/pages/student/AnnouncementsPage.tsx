import { useState, useEffect } from "react";
import {
  Box,
  Card,
  CardContent,
  Typography,
  List,
  ListItem,
  ListItemText,
  Chip,
  Button,
  CircularProgress,
  Alert,
  Grid,
  TextField,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Fade,
  Zoom,
  CardActionArea,
} from "@mui/material";
import CampaignIcon from "@mui/icons-material/Campaign";
import SearchIcon from "@mui/icons-material/Search";
import DeleteIcon from "@mui/icons-material/Delete";
import IconButton from "@mui/material/IconButton";
import Tooltip from "@mui/material/Tooltip";
import { announcementsService } from "../../api/announcements";
import { PageHeader } from "../../components/PageHeader";

interface Announcement {
  id: number;
  title: string;
  content: string;
  attachment: string | null;
  target_role: string;
  published_at: string;
  is_read: boolean;
  source?: string; // 'admin' ou 'system'
  system_type?: string | null; // 'jury_absence', 'jury_change', 'soutenance_postponed', 'soutenance_manual'
}

const SYSTEM_TYPE_LABELS: Record<string, { label: string; color: 'warning' | 'info' | 'secondary' }> = {
  jury_absence: { label: 'Absence jury', color: 'warning' },
  jury_change: { label: 'Changement jury', color: 'info' },
  soutenance_postponed: { label: 'Soutenance reportée', color: 'secondary' },
};

export default function StudentAnnouncements() {
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [filteredAnnouncements, setFilteredAnnouncements] = useState<Announcement[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [filterRead, setFilterRead] = useState<"all" | "unread" | "read">("all");

  useEffect(() => {
    fetchAnnouncements();
  }, []);

  useEffect(() => {
    // Appliquer les filtres
    let filtered = announcements;

    // Filtre par recherche
    if (searchTerm) {
      filtered = filtered.filter(ann =>
        ann.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
        ann.content.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }

    // Filtre par statut de lecture
    if (filterRead === "unread") {
      filtered = filtered.filter(ann => !ann.is_read);
    } else if (filterRead === "read") {
      filtered = filtered.filter(ann => ann.is_read);
    }

    setFilteredAnnouncements(filtered);
  }, [announcements, searchTerm, filterRead]);

  const fetchAnnouncements = async () => {
    try {
      setLoading(true);
      const res: any = await announcementsService.list('student');
      setAnnouncements(res.data || []);
    } catch (e) {
      setError("Erreur lors du chargement des annonces");
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  const markAsRead = async (id: number) => {
    try {
      await announcementsService.markAsRead(id);
      fetchAnnouncements();
      window.dispatchEvent(new Event('announcements:changed'));
    } catch (e) {
      console.error("Error marking as read:", e);
    }
  };

  const dismissAnnouncement = async (id: number) => {
    try {
      await announcementsService.dismiss(id);
      fetchAnnouncements();
      window.dispatchEvent(new Event('announcements:changed'));
    } catch (e) {
      console.error("Error dismissing announcement:", e);
    }
  };

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" mt={4}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box>
      <PageHeader
        icon={<CampaignIcon />}
        title="Annonces"
        subtitle="Consultez les annonces de l'administration"
      />

      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      {/* Filtres et recherche */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Grid container spacing={2} alignItems="center">
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                fullWidth
                placeholder="Rechercher une annonce..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                InputProps={{
                  startAdornment: <SearchIcon sx={{ mr: 1, color: 'text.secondary' }} />,
                }}
                size="small"
              />
            </Grid>
            <Grid size={{ xs: 12, md: 6 }}>
              <FormControl fullWidth size="small">
                <InputLabel>Filtrer par</InputLabel>
                <Select
                  value={filterRead}
                  label="Filtrer par"
                  onChange={(e) => setFilterRead(e.target.value as any)}
                >
                  <MenuItem value="all">Toutes les annonces</MenuItem>
                  <MenuItem value="unread">Non lues</MenuItem>
                  <MenuItem value="read">Lues</MenuItem>
                </Select>
              </FormControl>
            </Grid>
          </Grid>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
            {filteredAnnouncements.length} annonce(s) affichée(s) sur {announcements.length} totale(s)
          </Typography>
        </CardContent>
      </Card>

      {filteredAnnouncements.length === 0 ? (
        <Alert severity="info">
          {announcements.length === 0
            ? "Aucune annonce pour le moment"
            : "Aucune annonce ne correspond à vos filtres"
          }
        </Alert>
      ) : (
        <Grid container spacing={2}>
          {filteredAnnouncements.map((ann, index) => (
            <Grid size={{ xs: 12, md: 6 }} key={ann.id}>
              <Zoom in={true} style={{ transitionDelay: `${index * 50}ms` }}>
                <Card
                  onClick={() => markAsRead(ann.id)}
                  sx={{
                    borderRadius: 3,
                    cursor: "pointer",
                    transition: "all 0.3s ease-in-out",
                    border: ann.is_read ? "1px solid #e0e0e0" : "2px solid #1976d2",
                    backgroundColor: ann.is_read ? "#fff" : "#E3F2FD",
                    "&:hover": {
                      transform: "translateY(-4px)",
                      boxShadow: "0 8px 16px rgba(0,0,0,0.1)",
                    },
                  }}
                >
                  <CardContent>
                    <Box display="flex" alignItems="center" justifyContent="space-between" mb={1}>
                      <Box display="flex" alignItems="center" gap={1}>
                        <Typography fontWeight="bold" variant="h6">
                          {ann.title}
                        </Typography>
                        {!ann.is_read && (
                          <Chip size="small" label="Nouveau" color="primary" />
                        )}
                        {ann.source === 'system' && ann.system_type && SYSTEM_TYPE_LABELS[ann.system_type] ? (
                          <Chip
                            size="small"
                            label={SYSTEM_TYPE_LABELS[ann.system_type].label}
                            color={SYSTEM_TYPE_LABELS[ann.system_type].color}
                            variant="filled"
                          />
                        ) : null}
                      </Box>
                      <Tooltip title="Masquer cette annonce">
                        <IconButton
                          size="small"
                          onClick={(e) => {
                            e.stopPropagation();
                            dismissAnnouncement(ann.id);
                          }}
                          sx={{ color: 'text.secondary', '&:hover': { color: 'error.main' } }}
                        >
                          <DeleteIcon fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    </Box>
                    <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', mb: 2 }}>
                      {ann.content}
                    </Typography>
                    <Typography variant="caption" color="text.secondary" display="block" mb={1}>
                      {new Date(ann.published_at).toLocaleString()}
                    </Typography>
                    {ann.attachment && (
                      <Button
                        size="small"
                        href={announcementsService.downloadAttachment(ann.id)}
                        target="_blank"
                        onClick={(e) => e.stopPropagation()}
                      >
                        Télécharger le document
                      </Button>
                    )}
                  </CardContent>
                </Card>
              </Zoom>
            </Grid>
          ))}
        </Grid>
      )}
    </Box>
  );
}

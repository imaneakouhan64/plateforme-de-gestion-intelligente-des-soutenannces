import { useState, useEffect } from "react";
import {
  Box,
  Card,
  Chip,
  Alert,
  Stack,
  Divider,
  Typography,
  CardContent,
  Dialog,
  DialogTitle,
  DialogContent,
  IconButton,
} from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { PageHeader } from "../../components/PageHeader";
import { pageStyles } from "../../theme/pageStyles";
import SchoolIcon from "@mui/icons-material/School";
import EventIcon from "@mui/icons-material/Event";
import GroupsIcon from "@mui/icons-material/Groups";
import PlaceIcon from "@mui/icons-material/Place";

const API_BASE = "http://localhost:5000/api/v1";

type JuryMember = {
  id: number;
  nom: string;
  role: "president" | "member" | "supervisor";
};

type Soutenance = {
  id: number;
  date_debut: string;
  duree_minutes: number;
  salle: string | null;
  statut: "planned" | "done" | "cancelled" | "postponed";
  student_present: boolean | null;
  jury: JuryMember[];
};

const getStatusLabel = (statut: string) => {
  switch (statut) {
    case "planned":
      return "Planifiée";
    case "done":
      return "Terminée";
    case "postponed":
      return "Reportée";
    case "cancelled":
      return "Annulée";
    default:
      return statut;
  }
};

const getStatusColor = (statut: string) => {
  switch (statut) {
    case "planned":
      return "info";
    case "done":
      return "success";
    case "postponed":
      return "warning";
    case "cancelled":
      return "error";
    default:
      return "default";
  }
};

const getJuryRoleLabel = (role: string) =>
  role === "president"
    ? "Encadrant pédagogique"
    : role === "supervisor"
    ? "Encadrant"
    : "Membre";

const getJuryRoleColor = (role: string) =>
  role === "president" ? "primary" : role === "supervisor" ? "success" : "default";

function SoutenanceDetail({ soutenance, onClose }: { soutenance: Soutenance; onClose: () => void }) {
  const date = new Date(soutenance.date_debut);

  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        Détails de la soutenance
        <IconButton onClick={onClose} size="small">
          <CloseIcon />
        </IconButton>
      </DialogTitle>
      <DialogContent dividers>
        <Stack spacing={3} sx={{ pt: 1 }}>
          {/* ================= INFOS ================= */}
          <Typography variant="h6"><EventIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Informations Générales</Typography>
          <Divider />

          <Typography>
            <strong>Date :</strong> {date.toLocaleDateString()}
          </Typography>

          <Typography>
            <strong>Heure :</strong>{" "}
            {date.toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
          </Typography>

          <Typography>
            <strong>Durée :</strong> {soutenance.duree_minutes} minutes
          </Typography>

          <Typography>
            <strong>Salle :</strong> {soutenance.salle || "—"}
          </Typography>

          {soutenance.student_present !== null && (
            <Typography>
              <strong>Présence :</strong>{" "}
              {soutenance.student_present ? "Présent" : "Absent"}
            </Typography>
          )}

          <Chip
            label={getStatusLabel(soutenance.statut)}
            color={getStatusColor(soutenance.statut)}
            sx={{ width: "fit-content" }}
          />

          {/* ================= JURY ================= */}
          <Divider />
          <Typography variant="h6"><GroupsIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Jury</Typography>

          {soutenance.jury && soutenance.jury.length > 0 ? (
            <Stack spacing={1}>
              {soutenance.jury.map((j) => (
                <Box
                  key={j.id}
                  sx={{
                    p: 2,
                    borderRadius: 2,
                    backgroundColor: "#F9FAFB",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                  }}
                >
                  <Typography fontWeight="bold">
                    {j.nom}
                  </Typography>

                  <Chip
                    size="small"
                    label={getJuryRoleLabel(j.role)}
                    color={getJuryRoleColor(j.role)}
                  />
                </Box>
              ))}
            </Stack>
          ) : (
            <Typography color="text.secondary">
              Jury non encore affecté
            </Typography>
          )}

          {/* ================= INFO ================= */}
          <Divider />
          <Alert severity="info" sx={pageStyles.alert}>
            Merci de vous présenter 15 minutes avant l’heure prévue,
            muni de votre carte étudiante.
          </Alert>
        </Stack>
      </DialogContent>
    </Dialog>
  );
}

export default function StudentSoutenance() {
  const [soutenances, setSoutenances] = useState<Soutenance[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<Soutenance | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/student/soutenances`, {
      headers: {
        Authorization: `Bearer ${localStorage.getItem("token")}`,
      },
    })
      .then((res) => res.json())
      .then((data) => setSoutenances(Array.isArray(data) ? data : []))
      .catch(() => setSoutenances([]))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <Typography>Chargement...</Typography>;
  }

  return (
    <Box maxWidth={750} mx="auto">
      <PageHeader
        icon={<SchoolIcon />}
        title="Mes Soutenances"
        subtitle="Consultez vos soutenances et leurs détails"
      />

      {soutenances.length === 0 ? (
        <Alert severity="info" sx={pageStyles.alert}>
          Aucune soutenance n’est encore planifiée pour vous.
        </Alert>
      ) : (
        <Stack spacing={2}>
          {soutenances.map((s) => {
            const date = new Date(s.date_debut);
            return (
              <Card
                key={s.id}
                sx={{
                  ...pageStyles.card,
                  cursor: "pointer",
                  transition: "box-shadow 0.2s, transform 0.2s",
                  "&:hover": { boxShadow: 4, transform: "translateY(-2px)" },
                }}
                onClick={() => setSelected(s)}
              >
                <CardContent>
                  <Stack
                    direction="row"
                    justifyContent="space-between"
                    alignItems="center"
                    spacing={2}
                  >
                    <Box sx={{ minWidth: 0 }}>
                      <Typography variant="h6" fontWeight="bold">
                        {date.toLocaleDateString()} à{" "}
                        {date.toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </Typography>

                      <Stack
                        direction="row"
                        spacing={2}
                        alignItems="center"
                        sx={{ mt: 0.5, color: "text.secondary", flexWrap: "wrap" }}
                      >
                        <Typography variant="body2">
                          <PlaceIcon fontSize="inherit" sx={{ verticalAlign: "middle", mr: 0.5 }} />
                          {s.salle || "Salle non assignée"}
                        </Typography>
                        <Typography variant="body2">
                          <GroupsIcon fontSize="inherit" sx={{ verticalAlign: "middle", mr: 0.5 }} />
                          {s.jury.length} membre{s.jury.length > 1 ? "s" : ""} du jury
                        </Typography>
                      </Stack>
                    </Box>

                    <Stack direction="row" spacing={1} alignItems="center">
                      <Chip
                        size="small"
                        label={getStatusLabel(s.statut)}
                        color={getStatusColor(s.statut)}
                      />
                      <ChevronRightIcon color="action" />
                    </Stack>
                  </Stack>
                </CardContent>
              </Card>
            );
          })}
        </Stack>
      )}

      {selected && (
        <SoutenanceDetail soutenance={selected} onClose={() => setSelected(null)} />
      )}
    </Box>
  );
}

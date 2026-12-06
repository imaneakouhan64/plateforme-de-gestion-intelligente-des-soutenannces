import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Card,
  Chip,
  Grid,
  Stack,
  Button,
  Divider,
  Typography,
  CardContent,
  CardActionArea,
  Fade,
  Zoom,
} from "@mui/material";
import SchoolIcon from "@mui/icons-material/School";
import DescriptionIcon from "@mui/icons-material/Description";
import EventIcon from "@mui/icons-material/Event";
import GroupsIcon from "@mui/icons-material/Groups";
import DownloadIcon from "@mui/icons-material/Download";
import FolderIcon from "@mui/icons-material/Folder";
import CampaignIcon from "@mui/icons-material/Campaign";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";

const API_BASE = "http://localhost:5000/api/v1";

export default function StudentDashboard() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [dossier, setDossier] = useState<any>(null);
  const [unreadAnnonces, setUnreadAnnonces] = useState(0);
  const [rapports, setRapports] = useState<any[]>([]);
  const [soutenances, setSoutenances] = useState<any[]>([]);
  const nav = useNavigate();

  const user = JSON.parse(localStorage.getItem("user") || "{}");

  /* ================= FETCH DASHBOARD ================= */
  useEffect(() => {
    const token = localStorage.getItem("token");
    const headers = { Authorization: `Bearer ${token}` };

    fetch(`${API_BASE}/student/dashboard`, { headers })
      .then((res) => res.json())
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));

    // Tous les rapports de l'étudiant
    fetch(`${API_BASE}/student/rapports`, { headers })
      .then((res) => res.json())
      .then((list) => setRapports(Array.isArray(list) ? list : []))
      .catch(() => {});

    // Dossier de soutenance (campagne la plus pertinente)
    fetch(`${API_BASE}/defense/student/campaigns`, { headers })
      .then((res) => res.json())
      .then((campaigns) => {
        if (Array.isArray(campaigns) && campaigns.length > 0) {
          // Priorité : campagne active non expirée avec dossier validé > active non expirée > expirée
          const sorted = [...campaigns].sort((a: any, b: any) => {
            const aExpired = a.is_expired ? 1 : 0;
            const bExpired = b.is_expired ? 1 : 0;
            if (aExpired !== bExpired) return aExpired - bExpired;
            const aValidated = a.defense_file_status === 'validated' ? 0 : 1;
            const bValidated = b.defense_file_status === 'validated' ? 0 : 1;
            if (aValidated !== bValidated) return aValidated - bValidated;
            return new Date(b.end_date).getTime() - new Date(a.end_date).getTime();
          });
          setDossier(sorted[0]);
        }
      })
      .catch(() => {});

    // Annonces non lues
    fetch(`http://localhost:5000/api/announcements/unread-count`, { headers })
      .then((res) => res.json())
      .then((d) => setUnreadAnnonces(d.unread_count || 0))
      .catch(() => {});

    // Toutes les soutenances de l'étudiant
    fetch(`${API_BASE}/student/soutenances`, { headers })
      .then((res) => res.json())
      .then((list) => setSoutenances(Array.isArray(list) ? list : []))
      .catch(() => {});
  }, []);

  /* ================= DOWNLOAD PDF ================= */
  const downloadRapport = async (rapportId: number) => {
    const res = await fetch(
      `${API_BASE}/rapports/download/${rapportId}`,
      {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("token")}`,
        },
      }
    );

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "rapport.pdf";
    a.click();
  };

  /* ================= STATUS HELPERS ================= */
  const getRapportStatusLabel = (status?: string) =>
    status === "uploaded" || status === "pending"
      ? "En cours de vérification"
      : status === "validated"
        ? "Validé"
        : status === "rejected"
          ? "Refusé"
          : "En cours de vérification";

  const getRapportStatusColor = (status?: string) =>
    status === "uploaded" || status === "pending"
      ? "warning"
      : status === "validated"
        ? "success"
        : status === "rejected"
          ? "error"
          : "warning";

  if (loading) return <Typography>Chargement...</Typography>;
  if (!data) return <Typography color="error">Erreur chargement</Typography>;

  // Dernière soutenance non terminée (planned, postponed) → sinon la plus répite terminée
  const lastSoutenance = (() => {
    const now = new Date();
    const notDone = soutenances.filter((s: any) => s.statut !== "done" && s.statut !== "cancelled");
    if (notDone.length > 0) {
      // Priorité : planifiée à venir → planifiée passée → reportée
      const plannedFuture = notDone.find((s: any) => s.statut === "planned" && new Date(s.date_debut) >= now);
      if (plannedFuture) return plannedFuture;
      const plannedPast = notDone.find((s: any) => s.statut === "planned");
      if (plannedPast) return plannedPast;
      return notDone[0];
    }
    // Si tout est terminé/annulé, afficher la plus récente
    const done = [...soutenances].sort((a: any, b: any) => new Date(b.date_debut).getTime() - new Date(a.date_debut).getTime());
    return done[0] || null;
  })();

  // Statut du dossier de soutenance (campagne la plus pertinente)
  const dossierInfo = (() => {
    if (!dossier) return { label: "Aucune campagne", color: "default" as const, missing: 0 };
    const docs = dossier.required_documents || [];
    const missing = docs.filter(
      (d: any) => !d.submission && d.verification_status !== "approved"
    ).length;
    const hasContent = docs.some(
      (d: any) => d.submission || d.verification_status === "approved"
    );
    const status = dossier.defense_file_status;
    if (status === "validated") return { label: "Dossier validé", color: "success" as const, missing: 0 };
    if (status === "rejected") return { label: "Dossier rejeté", color: "error" as const, missing };
    if (missing === 0 && hasContent) return { label: "Dossier complet", color: "success" as const, missing: 0 };
    if (hasContent || status === "incomplete")
      return { label: `Incomplet — ${missing} doc(s) manquant(s)`, color: "warning" as const, missing };
    return { label: `Non déposé — ${missing} doc(s) requis`, color: "warning" as const, missing };
  })();

  return (
    <Box>
      {/* ================= HEADER ================= */}
      <Box mb={4} sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        <SchoolIcon sx={{ fontSize: 40, color: "primary.main" }} />

        <Box>
          <Typography variant="h4" fontWeight="bold">
            Bonjour {user?.prenom || ""}
          </Typography>

          <Typography color="text.secondary">
            {user?.prenom} {user?.name}
          </Typography>
        </Box>
      </Box>

      {/* ================= CONTENT ================= */}
      <Grid container spacing={3}>
        {/* ===== MES RAPPORTS ===== */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Box sx={{ backgroundColor: "#F5F6F8", borderRadius: 3, p: 2 }}>
            <Typography variant="h6" fontWeight="bold" mb={2}>
              <DescriptionIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Mes Rapports
            </Typography>

            {rapports.length > 0 ? (
              <Stack spacing={1.5}>
                {rapports.map((r) => (
                  <Card key={r.id} sx={{ borderRadius: 2 }}>
                    <CardContent sx={{ p: 2 }}>
                      <Typography fontWeight="bold" fontSize={14}>
                        {r.titre || "Rapport sans titre"}
                      </Typography>
                      <Typography color="text.secondary" fontSize={12} mt={0.5}>
                        {new Date(r.created_at).toLocaleDateString()}
                      </Typography>
                      <Stack direction="row" alignItems="center" justifyContent="space-between" mt={1.5}>
                        <Chip
                          size="small"
                          label={getRapportStatusLabel(r.status)}
                          color={getRapportStatusColor(r.status)}
                        />
                        <Button
                          size="small"
                          variant="outlined"
                          onClick={() => downloadRapport(r.id)}
                          startIcon={<DownloadIcon fontSize="small" />}
                        >
                          Télécharger
                        </Button>
                      </Stack>
                    </CardContent>
                  </Card>
                ))}
              </Stack>
            ) : (
              <Typography color="text.secondary" fontSize={13}>
                Aucun rapport soumis
              </Typography>
            )}
          </Box>
        </Grid>

        {/* ===== MA SOUTENANCE ===== */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Box sx={{ backgroundColor: "#F5F6F8", borderRadius: 3, p: 2 }}>
            <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
              <Typography variant="h6" fontWeight="bold">
                <EventIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Ma Soutenance
              </Typography>
              <Button size="small" endIcon={<ChevronRightIcon />} onClick={() => nav("/student/soutenance")}>
                Voir toutes
              </Button>
            </Box>

            {lastSoutenance ? (
              <Card sx={{ borderRadius: 2 }}>
                <CardContent sx={{ p: 2 }}>
                  <Typography fontWeight="bold" fontSize={14}>
                    {new Date(lastSoutenance.date_debut).toLocaleString()}
                  </Typography>
                  <Typography color="text.secondary" fontSize={12} mt={0.5}>
                    {lastSoutenance.salle || "Salle non définie"}
                  </Typography>
                  <Chip
                    size="small"
                    sx={{ mt: 1 }}
                    label={
                      lastSoutenance.statut === "planned"
                        ? "Planifiée"
                        : lastSoutenance.statut === "done"
                          ? "Terminée"
                          : lastSoutenance.statut === "postponed"
                            ? "Reportée"
                            : lastSoutenance.statut === "cancelled"
                              ? "Annulée"
                              : lastSoutenance.statut
                    }
                    color={
                      lastSoutenance.statut === "planned"
                        ? "info"
                        : lastSoutenance.statut === "done"
                          ? "success"
                          : lastSoutenance.statut === "postponed"
                            ? "warning"
                            : "error"
                    }
                  />
                  {lastSoutenance.jury && lastSoutenance.jury.length > 0 && (
                    <>
                      <Divider sx={{ my: 1 }} />
                      <Typography fontWeight="bold" fontSize={12}>
                        <GroupsIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Jury
                      </Typography>
                      <Stack spacing={0.5} mt={0.5}>
                        {lastSoutenance.jury.map((j: any) => (
                          <Box
                            key={j.id}
                            sx={{
                              display: "flex",
                              justifyContent: "space-between",
                              alignItems: "center",
                              backgroundColor: "#F9FAFB",
                              p: 0.8,
                              borderRadius: 1.5,
                            }}
                          >
                            <Typography fontSize={12}>{j.nom}</Typography>
                            <Chip
                              size="small"
                              label={
                                j.role === "president"
                                  ? "Encadrant pédagogique"
                                  : j.role === "supervisor"
                                    ? "Encadrant"
                                    : "Membre"
                              }
                            />
                          </Box>
                        ))}
                      </Stack>
                    </>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Typography color="text.secondary" fontSize={13}>
                Aucune soutenance planifiée
              </Typography>
            )}
          </Box>
        </Grid>

        {/* ===== DOSSIER DE SOUTENANCE ===== */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Card sx={{ borderRadius: 3, height: "100%" }}>
            <CardContent>
              <Typography variant="h6"><FolderIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Dossier de Soutenance</Typography>

              {dossier && (
                <Typography color="text.secondary" sx={{ mt: 0.5 }}>
                  {dossier.title}
                </Typography>
              )}

              <Stack spacing={1} mt={1}>
                <Chip
                  label={dossierInfo.label}
                  color={dossierInfo.color}
                  sx={{ width: "fit-content" }}
                />

                <Button
                  fullWidth
                  variant="outlined"
                  sx={{ mt: 1 }}
                  endIcon={<ChevronRightIcon />}
                  onClick={() => nav("/student/defense-file")}
                >
                  Gérer mon dossier
                </Button>
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        {/* ===== ANNONCES ===== */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Card sx={{ borderRadius: 3, height: "100%" }}>
            <CardContent>
              <Typography variant="h6"><CampaignIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Annonces</Typography>

              <Stack spacing={1} mt={1}>
                <Typography color="text.secondary">
                  {unreadAnnonces > 0
                    ? `${unreadAnnonces} annonce${unreadAnnonces > 1 ? "s" : ""} non lue${unreadAnnonces > 1 ? "s" : ""}`
                    : "Vous êtes à jour — aucune annonce non lue"}
                </Typography>

                {unreadAnnonces > 0 && (
                  <Chip label="Nouveau" color="primary" size="small" sx={{ width: "fit-content" }} />
                )}

                <Button
                  fullWidth
                  variant="outlined"
                  sx={{ mt: 1 }}
                  endIcon={<ChevronRightIcon />}
                  onClick={() => nav("/student/annonces")}
                >
                  Voir les annonces
                </Button>
              </Stack>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}

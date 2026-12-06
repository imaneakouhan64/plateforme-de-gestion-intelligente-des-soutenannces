import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Card,
  CardContent,
  Typography,
  Button,
  Chip,
  Grid,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Alert,
  CircularProgress,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
} from "@mui/material";
import DownloadIcon from "@mui/icons-material/Download";
import DescriptionIcon from "@mui/icons-material/Description";
import MenuBookIcon from "@mui/icons-material/MenuBook";
import PsychologyIcon from "@mui/icons-material/Psychology";
import { defenseService } from "../../services/defenseService";
import { getFiliereLabel } from "../../constants/filieres";

interface ApprovedReport {
  student_id: number;
  student_name: string;
  filiere: string;
  filename: string;
  submission_id: number;
  campaign_id: number;
  storage_path: string;
  uploaded_at: string;
}

interface Campaign {
  id: number;
  title: string;
  start_date: string;
  end_date: string;
}

export default function JuryDefenseDocuments() {
  const navigate = useNavigate();
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [selectedCampaign, setSelectedCampaign] = useState<number | null>(null);
  const [reports, setReports] = useState<ApprovedReport[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchCampaigns();
  }, []);

  const fetchCampaigns = async () => {
    try {
      const data = await defenseService.getJuryCampaigns();
      setCampaigns(data);
    } catch (error) {
      console.error("Error fetching campaigns:", error);
    }
  };

  const fetchApprovedReports = async (campaignId: number) => {
    setLoading(true);
    try {
      const data = await defenseService.getApprovedReports(campaignId);
      setReports(data);
    } catch (error) {
      console.error("Error fetching approved reports:", error);
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async (report: ApprovedReport) => {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(
        `http://localhost:5000/api/v1/defense/campaigns/${report.campaign_id}/documents/${report.submission_id}/download`,
        { headers: { Authorization: `Bearer ${token}` } }
      );

      if (!res.ok) {
        alert("Erreur lors du téléchargement");
        return;
      }

      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = report.filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error("Error downloading file:", error);
      alert("Erreur lors du téléchargement");
    }
  };

  const handleView = async (report: ApprovedReport) => {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(
        `http://localhost:5000/api/v1/defense/campaigns/${report.campaign_id}/documents/${report.submission_id}/view`,
        { headers: { Authorization: `Bearer ${token}` } }
      );

      if (!res.ok) {
        alert("Erreur lors de la consultation du document");
        return;
      }

      const contentType = res.headers.get('content-type') || 'application/pdf';
      const blob = await res.blob();
      const url = window.URL.createObjectURL(new Blob([blob], { type: contentType }));
      window.open(url, "_blank");
      setTimeout(() => window.URL.revokeObjectURL(url), 60000);
    } catch (error) {
      console.error("Error viewing file:", error);
      alert("Erreur lors de la consultation du document");
    }
  };

  return (
    <Box>
      {/* Header - Style cohérent avec jury dashboard */}
      <Box mb={4} sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        <MenuBookIcon sx={{ fontSize: 40, color: "primary.main" }} />

        <Box sx={{ flexGrow: 1 }}>
          <Typography variant="h4" fontWeight="bold">
            Rapports de Soutenance Validés
          </Typography>

          <Typography color="text.secondary">
            Accédez au rapport de stage des étudiants dont le dossier de soutenance est complet et validé.
          </Typography>
        </Box>

        <Button
          variant="contained"
          startIcon={<PsychologyIcon />}
          onClick={() => navigate("/jury/copilot")}
          sx={{ whiteSpace: "nowrap" }}
        >
          Copilot IA
        </Button>
      </Box>

      <Box mb={3}>
        <FormControl sx={{ minWidth: 300 }}>
          <InputLabel>Session de soutenance</InputLabel>
          <Select
            value={selectedCampaign || ""}
            label="Session de soutenance"
            onChange={(e) => {
              const value = e.target.value as number;
              setSelectedCampaign(value);
              if (value) fetchApprovedReports(value);
            }}
          >
            {campaigns.map((c) => (
              <MenuItem key={c.id} value={c.id}>
                {c.title} ({new Date(c.start_date).toLocaleDateString()} -{" "}
                {new Date(c.end_date).toLocaleDateString()})
              </MenuItem>
            ))}
          </Select>
        </FormControl>
      </Box>

      {loading ? (
        <Box display="flex" justifyContent="center" mt={4}>
          <CircularProgress />
        </Box>
      ) : selectedCampaign ? (
        reports.length === 0 ? (
          <Alert severity="info" sx={{ borderRadius: 3 }}>
            Aucun rapport validé pour cette session.
          </Alert>
        ) : (
          <TableContainer component={Paper} sx={{ borderRadius: 3 }}>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell>Étudiant</TableCell>
                  <TableCell>Filière</TableCell>
                  <TableCell>Fichier</TableCell>
                  <TableCell>Date de dépôt</TableCell>
                  <TableCell>Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {reports.map((report, index) => (
                  <TableRow key={index} sx={{ "&:hover": { backgroundColor: "#F5F5F5" } }}>
                    <TableCell>
                      <Typography fontWeight="bold">{report.student_name}</Typography>
                    </TableCell>
                    <TableCell>
                      <Chip label={getFiliereLabel(report.filiere) || "—"} size="small" color="info" />
                    </TableCell>
                    <TableCell>
                      <Box display="flex" alignItems="center" gap={1}>
                        <DescriptionIcon fontSize="small" />
                        <Typography variant="body2">{report.filename}</Typography>
                      </Box>
                    </TableCell>
                    <TableCell>
                      {new Date(report.uploaded_at).toLocaleDateString()}
                    </TableCell>
                    <TableCell>
                      <Box display="flex" gap={1}>
                        <Button
                          size="small"
                          variant="outlined"
                          onClick={() => handleView(report)}
                          sx={{ borderRadius: 2 }}
                        >
                          Consulter
                        </Button>
                        <Button
                          size="small"
                          variant="contained"
                          startIcon={<DownloadIcon />}
                          onClick={() => handleDownload(report)}
                          sx={{ borderRadius: 2 }}
                        >
                          Télécharger
                        </Button>
                      </Box>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )
      ) : (
        <Alert severity="info" sx={{ borderRadius: 3 }}>
          Sélectionnez une session pour voir les rapports validés.
        </Alert>
      )}
    </Box>
  );
}

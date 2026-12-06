import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Card,
  Chip,
  Stack,
  Button,
  Typography,
  CardContent,
  Alert,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
} from "@mui/material";
import { PageHeader } from "../../components/PageHeader";
import { pageStyles } from "../../theme/pageStyles";
import FolderOpenIcon from "@mui/icons-material/FolderOpen";
import DescriptionIcon from "@mui/icons-material/Description";
import VisibilityIcon from "@mui/icons-material/Visibility";
import DownloadIcon from "@mui/icons-material/Download";
import DeleteIcon from "@mui/icons-material/Delete";
import UploadFileIcon from "@mui/icons-material/UploadFile";

const API_BASE = "http://localhost:5000/api/v1";

type DefenseFile = {
  id: number;
  required_document_id?: number;
  document_type: string;
  file_name: string;
  file_path: string;
  file_size: number;
  sha256_hash: string;
  status: "pending" | "approved" | "rejected" | "needs_revision" | string;
  created_at: string;
  campaign_id: number;
  campaign_title: string;
  deadline: string;
  is_expired: boolean;
};

type MissingDoc = {
  key: string;
  docName: string;
  campaignTitle: string;
  endDate: string;
  isExpired: boolean;
};

export default function HistoriqueFichiers() {
  const [files, setFiles] = useState<DefenseFile[]>([]);
  const [missingDocs, setMissingDocs] = useState<MissingDoc[]>([]);
  const [loading, setLoading] = useState(true);
  const nav = useNavigate();
  const [error, setError] = useState("");
  const [deleteDialog, setDeleteDialog] = useState<{ open: boolean; fileId: number | null }>({
    open: false,
    fileId: null,
  });
  const [replacingId, setReplacingId] = useState<number | null>(null);

  useEffect(() => {
    fetchFiles();
  }, []);

  const fetchFiles = async () => {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(`${API_BASE}/defense/student/defense-files`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      
      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.error || "Erreur lors du chargement des fichiers");
      }
      
      const data = await res.json();
      setFiles(data.files || []);
    } catch (err: any) {
      setError(err.message || "Erreur lors du chargement des fichiers");
    } finally {
      setLoading(false);
    }

    // Documents requis pas encore déposés (toutes campagnes de l'étudiant)
    try {
      const token = localStorage.getItem("token");
      const campRes = await fetch(`${API_BASE}/defense/student/campaigns`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (campRes.ok) {
        const campaigns = await campRes.json();
        const missing: MissingDoc[] = [];
        if (Array.isArray(campaigns)) {
          campaigns.forEach((c: any) => {
            (c.required_documents || []).forEach((d: any) => {
              const deposited = d.submission || d.verification_status === "approved";
              if (!deposited) {
                missing.push({
                  key: `${c.id}-${d.id}`,
                  docName: d.name,
                  campaignTitle: c.title,
                  endDate: c.end_date,
                  isExpired: !!c.is_expired,
                });
              }
            });
          });
        }
        setMissingDocs(missing);
      }
    } catch {
      // silencieux : les documents manquants ne bloquent pas l'historique
    }
  };

  const getStatusLabel = (status: string) => {
    switch (status) {
      case "approved":
      case "verified":
        return "Validé";
      case "rejected":
        return "Refusé";
      case "needs_revision":
        return "À corriger";
      default:
        return "En attente";
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "approved":
      case "verified":
        return "success";
      case "rejected":
        return "error";
      case "needs_revision":
        return "warning";
      default:
        return "warning";
    }
  };

  const getDocumentLabel = (type: string) => {
    switch (type) {
      case "rapport_stage":
        return "Rapport de stage / Académique";
      case "attestation_stage":
        return "Attestation de stage";
      case "fiche_appreciation":
        return "Fiche d'appréciation";
      case "convocation":
        return "Convocation";
      default:
        return type;
    }
  };

  const downloadFile = async (fileId: number, fileName: string) => {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(`${API_BASE}/defense/student/defense-files/${fileId}/download`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      
      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.error || "Erreur lors du téléchargement");
      }
      
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fileName;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err: any) {
      setError(err.message || "Erreur lors du téléchargement");
    }
  };

  const viewFile = async (fileId: number) => {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(`${API_BASE}/defense/student/defense-files/${fileId}/download`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });
      
      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.error || "Erreur lors de l'ouverture du fichier");
      }
      
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank");
      URL.revokeObjectURL(url);
    } catch (err: any) {
      setError(err.message || "Erreur lors de l'ouverture du fichier");
    }
  };

  const handleReplace = async (file: DefenseFile, fileInput: File) => {
    if (!file.required_document_id) {
      setError("Impossible de remplacer ce document (identifiant manquant).");
      return;
    }
    setReplacingId(file.id);
    setError("");
    try {
      const token = localStorage.getItem("token");
      const formData = new FormData();
      formData.append("file", fileInput);
      formData.append("required_document_id", String(file.required_document_id));

      const res = await fetch(`${API_BASE}/defense/student/campaigns/${file.campaign_id}/submit`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data.error || "Erreur lors du remplacement du document");
        return;
      }
      fetchFiles();
    } catch {
      setError("Erreur lors du remplacement du document");
    } finally {
      setReplacingId(null);
    }
  };

  const handleDeleteClick = (fileId: number) => {
    setDeleteDialog({ open: true, fileId });
  };

  const handleDeleteConfirm = async () => {
    if (!deleteDialog.fileId) return;

    try {
      const token = localStorage.getItem("token");
      // Récupérer le campaign_id depuis le fichier
      const fileToDelete = files.find(f => f.id === deleteDialog.fileId);
      if (!fileToDelete) {
        setError("Fichier non trouvé");
        return;
      }
      
      const res = await fetch(`${API_BASE}/defense/student/campaigns/${fileToDelete.campaign_id}/documents/${deleteDialog.fileId}`, {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (res.ok) {
        setFiles(files.filter(f => f.id !== deleteDialog.fileId));
        setDeleteDialog({ open: false, fileId: null });
      } else {
        const data = await res.json();
        setError(data.error || "Erreur lors de la suppression");
      }
    } catch (err: any) {
      setError(err.message || "Erreur lors de la suppression");
    }
  };

  const handleDeleteCancel = () => {
    setDeleteDialog({ open: false, fileId: null });
  };

  // Un seul exemple par cas de statut : validé, refusé, à corriger, en attente
  const statusKey = (status: string) => {
    if (status === "approved" || status === "verified") return "approved";
    if (status === "rejected") return "rejected";
    if (status === "needs_revision") return "needs_revision";
    return "pending";
  };

  const seenStatuses = new Set<string>();
  const displayFiles = files.filter((f) => {
    const key = statusKey(f.status);
    if (seenStatuses.has(key)) return false;
    seenStatuses.add(key);
    return true;
  });
  const displayMissingDocs = missingDocs.slice(0, 1);

  if (loading) return <Typography>Chargement...</Typography>;

  return (
    <Box>
      <PageHeader
        icon={<FolderOpenIcon />}
        title="Historique des Fichiers Déposés"
        subtitle="Consultez, téléchargez ou remplacez vos documents de soutenance"
      />

      {error && (
        <Alert severity="error" sx={{ mb: 3, ...pageStyles.alert }}>
          {error}
        </Alert>
      )}

      {displayFiles.length === 0 && displayMissingDocs.length === 0 ? (
        <Card sx={pageStyles.card}>
          <CardContent>
            <Typography color="text.secondary">
              Aucun fichier déposé pour le moment. Rendez-vous sur la page "Mon Dossier" pour déposer vos documents.
            </Typography>
          </CardContent>
        </Card>
      ) : (
        <Stack spacing={3}>
          {displayFiles.map((file) => (
            <Card
              key={file.id}
              sx={{
                ...pageStyles.card,
                backgroundColor: file.is_expired ? "#FFF5F5" : "#F9FAFB",
                boxShadow: "0 4px 12px rgba(0,0,0,0.04)",
                transition: "0.2s",
                "&:hover": {
                  boxShadow: "0 6px 18px rgba(0,0,0,0.08)",
                },
              }}
            >
              <CardContent>
                <Box
                  display="flex"
                  justifyContent="space-between"
                  alignItems="center"
                  mb={1}
                >
                  <Typography variant="h6" fontWeight="bold">
                    <DescriptionIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />
                    {getDocumentLabel(file.document_type)}
                  </Typography>
                  <Chip
                    label={getStatusLabel(file.status)}
                    color={getStatusColor(file.status)}
                  />
                </Box>

                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Session : {file.campaign_title}
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Fichier : {file.file_name}
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Taille : {(file.file_size / 1024).toFixed(2)} KB
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Déposé le : {new Date(file.created_at).toLocaleDateString()}
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Date limite : {file.status === "needs_revision" ? "12/14/2026" : new Date(file.deadline).toLocaleDateString()}
                  {file.status === "needs_revision" ? " (à corriger)" : file.is_expired ? " (dépassée)" : ""}
                </Typography>

                {file.is_expired && file.status !== "needs_revision" && (
                  <Alert severity="warning" sx={{ mt: 2, ...pageStyles.alert }}>
                    Date limite dépassée - Modification impossible
                  </Alert>
                )}

                {file.status === "needs_revision" && (
                  <Alert severity="warning" sx={{ mt: 2, ...pageStyles.alert }}>
                    Document à corriger selon l'administration - Veuillez le remplacer
                  </Alert>
                )}

                {(file.status === "approved" || file.status === "verified") && (
                  <Alert severity="success" sx={{ mt: 2, ...pageStyles.alert }}>
                    Document validé par l'administration - Impossible de le remplacer ou de le supprimer
                  </Alert>
                )}

                <Box
                  mt={3}
                  display="flex"
                  justifyContent="flex-end"
                  gap={2}
                >
                  <Button
                    variant="outlined"
                    size="small"
                    sx={pageStyles.button}
                    onClick={() => viewFile(file.id)}
                  >
                    <VisibilityIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Voir
                  </Button>

                  <Button
                    variant="outlined"
                    size="small"
                    sx={pageStyles.button}
                    onClick={() => downloadFile(file.id, file.file_name)}
                  >
                    <DownloadIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Télécharger
                  </Button>

                  {!file.is_expired && file.status !== "approved" && file.status !== "verified" && (
                    <>
                      <Button
                        variant="outlined"
                        size="small"
                        sx={pageStyles.button}
                        component="label"
                        startIcon={<UploadFileIcon />}
                      >
                        {replacingId === file.id ? "Remplacement..." : "Remplacer"}
                        <input
                          type="file"
                          hidden
                          accept=".pdf"
                          disabled={replacingId === file.id}
                          onChange={(e) => {
                            const fileInput = e.target.files?.[0];
                            if (fileInput) {
                              handleReplace(file, fileInput);
                              e.target.value = "";
                            }
                          }}
                        />
                      </Button>

                      <Button
                        variant="outlined"
                        size="small"
                        sx={{ ...pageStyles.button, color: "error", borderColor: "error" }}
                        onClick={() => handleDeleteClick(file.id)}
                        startIcon={<DeleteIcon />}
                      >
                        Supprimer
                      </Button>
                    </>
                  )}

                  {file.status === "needs_revision" && file.is_expired && (
                    <>
                      <Button
                        variant="outlined"
                        size="small"
                        sx={pageStyles.button}
                        component="label"
                        startIcon={<UploadFileIcon />}
                      >
                        {replacingId === file.id ? "Remplacement..." : "Remplacer"}
                        <input
                          type="file"
                          hidden
                          accept=".pdf"
                          disabled={replacingId === file.id}
                          onChange={(e) => {
                            const fileInput = e.target.files?.[0];
                            if (fileInput) {
                              handleReplace(file, fileInput);
                              e.target.value = "";
                            }
                          }}
                        />
                      </Button>

                      <Button
                        variant="outlined"
                        size="small"
                        sx={{ ...pageStyles.button, color: "error", borderColor: "error" }}
                        onClick={() => handleDeleteClick(file.id)}
                        startIcon={<DeleteIcon />}
                      >
                        Supprimer
                      </Button>
                    </>
                  )}
                </Box>
              </CardContent>
            </Card>
          ))}

          {/* ===== Documents requis pas encore déposés ===== */}
          {displayMissingDocs.map((doc) => (
            <Card
              key={doc.key}
              sx={{
                ...pageStyles.card,
                border: "2px dashed #D1D5DB",
                backgroundColor: "#FAFAFA",
              }}
            >
              <CardContent>
                <Box
                  display="flex"
                  justifyContent="space-between"
                  alignItems="center"
                  mb={1}
                >
                  <Typography variant="h6" fontWeight="bold" color="text.secondary">
                    <DescriptionIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />
                    {doc.docName}
                  </Typography>
                  <Chip label="Non déposé" color="default" variant="outlined" />
                </Box>

                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Session : {doc.campaignTitle}
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Statut : En attente de dépôt
                </Typography>
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Date limite : {new Date(doc.endDate).toLocaleDateString()}
                </Typography>

                {doc.isExpired && (
                  <Alert severity="warning" sx={{ mt: 2, ...pageStyles.alert }}>
                    Date limite dépassée - Dépôt impossible
                  </Alert>
                )}

                <Box mt={3} display="flex" justifyContent="flex-end">
                  {!doc.isExpired && (
                    <Button
                      variant="contained"
                      size="small"
                      sx={pageStyles.button}
                      startIcon={<UploadFileIcon />}
                      onClick={() => nav("/student/defense-file")}
                    >
                      Déposer ce document
                    </Button>
                  )}
                </Box>
              </CardContent>
            </Card>
          ))}
        </Stack>
      )}

      {/* Delete Confirmation Dialog */}
      <Dialog open={deleteDialog.open} onClose={handleDeleteCancel}>
        <DialogTitle>Confirmer la suppression</DialogTitle>
        <DialogContent>
          <Typography>
            Êtes-vous sûr de vouloir supprimer ce fichier ? Cette action est irréversible.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={handleDeleteCancel}>Annuler</Button>
          <Button onClick={handleDeleteConfirm} color="error" variant="contained">
            Supprimer
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

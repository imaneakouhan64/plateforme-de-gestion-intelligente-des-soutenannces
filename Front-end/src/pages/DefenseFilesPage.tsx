import { useState, useEffect } from "react";
import {
  Box,
  Card,
  CardContent,
  Typography,
  Button,
  Chip,
  Grid,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  IconButton,
  Alert,
  CircularProgress,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  Divider,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import EditIcon from "@mui/icons-material/Edit";
import DeleteIcon from "@mui/icons-material/Delete";
import CancelIcon from "@mui/icons-material/Cancel";
import VisibilityIcon from "@mui/icons-material/Visibility";
import FolderIcon from "@mui/icons-material/Folder";
import DownloadIcon from "@mui/icons-material/Download";
import { defenseService } from "../services/defenseService";
import { getStatusColor, getStatusLabel, getVerificationStatusLabel, getVerificationStatusColor } from "../utils/defenseUtils";
import { FILIERES, NIVEAUX } from "../constants/filieres";

interface RequiredDocument {
  id?: number;
  name: string;
  description: string;
  document_type: "digital" | "physical" | "both";
  is_required: boolean;
  order: number;
}

interface Campaign {
  id: number;
  title: string;
  description: string;
  start_date: string;
  end_date: string;
  filieres: string[];
  semestres: string[];
  is_active: boolean;
  required_documents: RequiredDocument[];
  required_documents_count: number;
}

interface StudentFile {
  id: number | null;
  campaign_id: number;
  student_id: number;
  student_name: string;
  status: string;
  submitted_at: string | null;
  document_count: number;
  verified_count: number;
  required_count?: number;
  has_dossier?: boolean;
  defense_date?: string | null;
}

interface DocumentStatus {
  required_document: RequiredDocument;
  submission: any;
  verification: any;
}

export default function DefenseFilesPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [selectedCampaign, setSelectedCampaign] = useState<Campaign | null>(null);
  const [studentFiles, setStudentFiles] = useState<StudentFile[]>([]);
  const [selectedStudentFile, setSelectedStudentFile] = useState<any>(null);
  const [documentsStatus, setDocumentsStatus] = useState<DocumentStatus[]>([]);

  // Dialog states
  const [campaignDialogOpen, setCampaignDialogOpen] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [loading, setLoading] = useState(false);

  // Form state
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    start_date: "",
    end_date: "",
    filieres: [] as string[],
    semestres: [] as string[],
    required_documents: [] as RequiredDocument[],
  });

  const handleDownloadDocument = async (submissionId: number, filename: string) => {
    if (!selectedCampaign) return;
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(
        `http://localhost:5000/api/v1/defense/campaigns/${selectedCampaign.id}/documents/${submissionId}/view`,
        { headers: { Authorization: `Bearer ${token}` } }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => null);
        alert(err?.error || "Erreur lors de l'ouverture du fichier");
        return;
      }
      const contentType = res.headers.get('content-type') || 'application/pdf';
      const blob = await res.blob();
      // Ouvrir toujours dans le navigateur
      const url = window.URL.createObjectURL(new Blob([blob], { type: contentType }));
      window.open(url, "_blank");
      setTimeout(() => window.URL.revokeObjectURL(url), 60000);
    } catch {
      alert("Erreur de connexion");
    }
  };

  // Verification dialog
  const [verifyDialogOpen, setVerifyDialogOpen] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState<any>(null);
  const [verifyStatus, setVerifyStatus] = useState("approved");
  const [verifyComment, setVerifyComment] = useState("");

  useEffect(() => {
    fetchCampaigns();
  }, []);

  const fetchCampaigns = async () => {
    setLoading(true);
    try {
      const data = await defenseService.getCampaigns();
      setCampaigns(data);
    } catch (error) {
      console.error("Error fetching campaigns:", error);
    } finally {
      setLoading(false);
    }
  };

  const fetchStudentFiles = async (campaignId: number) => {
    try {
      const data = await defenseService.getStudentFiles(campaignId);
      // Tous les étudiants ciblés apparaissent : les non-dépôts sont visibles
      // avec le statut "Non déposé" pour que l'admin voie qui doit encore déposer.
      setStudentFiles(data);
    } catch (error) {
      console.error("Error fetching student files:", error);
    }
  };

  const fetchStudentFileDetails = async (campaignId: number, studentId: number) => {
    try {
      const data = await defenseService.getStudentFileDetails(campaignId, studentId);
      setSelectedStudentFile(data.defense_file);
      setDocumentsStatus(data.documents_status);
    } catch (error) {
      console.error("Error fetching student file details:", error);
    }
  };

  const handleCreateCampaign = async () => {
    // Validation des champs obligatoires
    if (!formData.title.trim()) {
      alert("Le titre est obligatoire");
      return;
    }
    if (!formData.start_date || !formData.end_date) {
      alert("Les dates de début et de fin sont obligatoires");
      return;
    }
    if (new Date(formData.start_date) > new Date(formData.end_date)) {
      alert("La date de fin doit être après la date de début");
      return;
    }

    setLoading(true);
    try {
      const res = await defenseService.createCampaign(formData);
      if (res.ok) {
        setCampaignDialogOpen(false);
        resetForm();
        fetchCampaigns();
      } else {
        const error = await res.json();
        alert(`Erreur: ${error.error || 'Erreur lors de la création'}`);
      }
    } catch (error) {
      console.error("Error creating campaign:", error);
      alert("Erreur de connexion au serveur");
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateCampaign = async () => {
    if (!selectedCampaign) return;

    try {
      const res = await defenseService.updateCampaign(selectedCampaign.id, formData);
      if (res.ok) {
        setCampaignDialogOpen(false);
        resetForm();
        fetchCampaigns();
      }
    } catch (error) {
      console.error("Error updating campaign:", error);
    }
  };

  const handleDeleteCampaign = async (campaignId: number) => {
    if (!confirm("Êtes-vous sûr de vouloir supprimer cette session ?")) return;

    try {
      await defenseService.deleteCampaign(campaignId);
      fetchCampaigns();
    } catch (error) {
      console.error("Error deleting campaign:", error);
    }
  };

  const handleVerifyDocument = async () => {
    if (!selectedStudentFile || !selectedDoc) return;

    try {
      const res = await defenseService.verifyDocument(
        selectedStudentFile.campaign_id,
        selectedStudentFile.student_id,
        {
          submission_id: selectedDoc.submission?.id,
          required_document_id: selectedDoc.required_document.id,
          document_type: selectedDoc.submission ? "digital" : "physical",
          status: verifyStatus,
          comment: verifyComment,
        }
      );
      if (res.ok) {
        setVerifyDialogOpen(false);
        fetchStudentFileDetails(selectedStudentFile.campaign_id, selectedStudentFile.student_id);
        fetchStudentFiles(selectedStudentFile.campaign_id);
      }
    } catch (error) {
      console.error("Error verifying document:", error);
    }
  };

  const handleDownloadZip = async () => {
    if (!selectedStudentFile) return;
    try {
      const token = localStorage.getItem('token');
      const res = await fetch(
        `http://localhost:5000/api/v1/defense/campaigns/${selectedStudentFile.campaign_id}/students/${selectedStudentFile.student_id}/download-zip`,
        {
          headers: { 'Authorization': `Bearer ${token}` }
        }
      );
      if (res.ok) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `Dossier_${selectedStudentFile.student_name}.zip`;
        a.click();
        window.URL.revokeObjectURL(url);
      } else {
        alert('Erreur lors du téléchargement ZIP');
      }
    } catch (error) {
      console.error("Error downloading ZIP:", error);
      alert('Erreur de connexion');
    }
  };

  const openCreateDialog = () => {
    setEditMode(false);
    resetForm();
    setCampaignDialogOpen(true);
  };

  const openEditDialog = (campaign: Campaign) => {
    setEditMode(true);
    setSelectedCampaign(campaign);
    setFormData({
      title: campaign.title,
      description: campaign.description,
      start_date: campaign.start_date.split("T")[0],
      end_date: campaign.end_date.split("T")[0],
      filieres: campaign.filieres,
      semestres: campaign.semestres,
      required_documents: campaign.required_documents,
    });
    setCampaignDialogOpen(true);
  };

  const resetForm = () => {
    setFormData({
      title: "",
      description: "",
      start_date: "",
      end_date: "",
      filieres: [],
      semestres: [],
      required_documents: [],
    });
    setSelectedCampaign(null);
  };

  const addRequiredDocument = () => {
    setFormData({
      ...formData,
      required_documents: [
        ...formData.required_documents,
        {
          name: "",
          description: "",
          document_type: "both",
          is_required: true,
          order: formData.required_documents.length,
        },
      ],
    });
  };

  const updateRequiredDocument = (index: number, field: string, value: any) => {
    const updatedDocs = [...formData.required_documents];
    updatedDocs[index] = { ...updatedDocs[index], [field]: value };
    setFormData({ ...formData, required_documents: updatedDocs });
  };

  const removeRequiredDocument = (index: number) => {
    setFormData({
      ...formData,
      required_documents: formData.required_documents.filter((_, i) => i !== index),
    });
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
      {/* Header - Style cohérent avec dashboard admin */}
      <Box mb={4} sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        <FolderIcon sx={{ fontSize: 40, color: "primary.main" }} />

        <Box>
          <Typography variant="h4" fontWeight="bold">
            Gestion des Dossiers de Soutenance
          </Typography>

          <Typography color="text.secondary">
            Administrez les sessions et vérifiez les dossiers étudiants
          </Typography>
        </Box>
      </Box>

      {/* Sélection de session */}
      <Box mb={3} sx={{ display: "flex", gap: 2, alignItems: "center" }}>
        <FormControl sx={{ minWidth: 300 }}>
          <InputLabel>Session de soutenance</InputLabel>
          <Select
            value={selectedCampaign?.id ?? ""}
            label="Session de soutenance"
            onChange={(e) => {
              const campaign = campaigns.find((c) => c.id === e.target.value);
              setSelectedCampaign(campaign || null);
              if (campaign) {
                fetchStudentFiles(campaign.id);
              } else {
                setStudentFiles([]);
              }
            }}
          >
            <MenuItem value="">
              <em>Sélectionner une session</em>
            </MenuItem>
            {campaigns.map((campaign) => (
              <MenuItem key={campaign.id} value={campaign.id}>
                {campaign.title}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
        {selectedCampaign && (
          <Chip
            label={selectedCampaign.is_active ? "Active" : "Inactive"}
            color={selectedCampaign.is_active ? "success" : "default"}
            size="small"
          />
        )}
        <Box sx={{ flexGrow: 1 }} />
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={openCreateDialog}
          sx={{ borderRadius: 2 }}
        >
          Nouvelle Session
        </Button>
      </Box>

      {/* Dossiers Étudiants */}
      <Box>
        {selectedCampaign ? (
            <TableContainer component={Paper} sx={{ borderRadius: 3 }}>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>Étudiant (ID)</TableCell>
                    <TableCell>Date de soutenance</TableCell>
                    <TableCell>Statut</TableCell>
                    <TableCell>Documents déposés</TableCell>
                    <TableCell>Documents vérifiés</TableCell>
                    <TableCell>Soumis le</TableCell>
                    <TableCell>Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {studentFiles.map((file) => (
                    <TableRow key={file.id ?? `student-${file.student_id}`} sx={{ "&:hover": { backgroundColor: "#F5F5F5" } }}>
                      <TableCell>
                        {file.student_name}
                        <Typography variant="caption" color="text.secondary" display="block">
                          ID: {file.student_id}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        {file.defense_date
                          ? new Date(file.defense_date + "T00:00:00").toLocaleDateString("fr-FR")
                          : "—"}
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={getStatusLabel(file.status)}
                          color={getStatusColor(file.status)}
                          size="small"
                        />
                      </TableCell>
                      <TableCell>
                        {file.document_count} / {file.required_count ?? "—"}
                      </TableCell>
                      <TableCell>
                        {file.verified_count} / {file.required_count ?? "—"}
                      </TableCell>
                      <TableCell>
                        {file.submitted_at
                          ? new Date(file.submitted_at).toLocaleDateString()
                          : "—"}
                      </TableCell>
                      <TableCell>
                        <IconButton
                          size="small"
                          onClick={() =>
                            fetchStudentFileDetails(file.campaign_id, file.student_id)
                          }
                        >
                          <VisibilityIcon />
                        </IconButton>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          ) : (
            <Alert severity="info" sx={{ borderRadius: 3 }}>
              Sélectionnez une session pour voir les dossiers
            </Alert>
          )}

          {/* Student File Details Dialog - Style cohérent */}
          <Dialog
            open={!!selectedStudentFile}
            onClose={() => setSelectedStudentFile(null)}
            maxWidth="md"
            fullWidth
            PaperProps={{ sx: { borderRadius: 3 } }}
          >
            <DialogTitle sx={{ fontWeight: "bold" }}>
              Dossier de {selectedStudentFile?.student_name}
              <Button
                variant="outlined"
                size="small"
                startIcon={<DownloadIcon />}
                onClick={handleDownloadZip}
                sx={{ ml: 2 }}
              >
                Télécharger ZIP
              </Button>
              <IconButton
                onClick={() => setSelectedStudentFile(null)}
                sx={{ position: "absolute", right: 8, top: 8 }}
              >
                <CancelIcon />
              </IconButton>
            </DialogTitle>

            <DialogContent>
              {selectedStudentFile && (
                <Box>
                  <Box mb={2}>
                    <Chip
                      label={getStatusLabel(selectedStudentFile.status)}
                      color={getStatusColor(selectedStudentFile.status) as any}
                    />
                  </Box>

                  <Divider sx={{ my: 2 }} />

                  <Typography variant="h6" mb={1}>
                    Documents
                  </Typography>

                  {/* Résumé : quels documents manquent */}
                  {(() => {
                    const missing = documentsStatus.filter(
                      (d: any) => !d.submission && !d.verification
                    );
                    const deposited = documentsStatus.filter((d: any) => d.submission).length;
                    return (
                      <Box display="flex" gap={1} flexWrap="wrap" mb={2}>
                        <Chip
                          size="small"
                          label={`${deposited}/${documentsStatus.length} documents déposés`}
                          color={missing.length === 0 ? "success" : "warning"}
                        />
                        {missing.length > 0 && (
                          <Chip
                            size="small"
                            color="error"
                            variant="outlined"
                            label={`Manquant : ${missing.map((d: any) => d.required_document.name).join(", ")}`}
                          />
                        )}
                      </Box>
                    );
                  })()}

                  {documentsStatus.map((docStatus, index) => (
                    <Box
                      key={index}
                      sx={{
                        p: 2,
                        mb: 2,
                        border: "1px solid #e0e0e0",
                        borderRadius: 2,
                        transition: "all 0.2s ease-in-out",
                        "&:hover": {
                          borderColor: "#1976d2",
                          backgroundColor: "#F9FAFB",
                        },
                      }}
                    >
                      <Box
                        display="flex"
                        justifyContent="space-between"
                        alignItems="center"
                        mb={1}
                      >
                        <Typography fontWeight="bold">
                          {docStatus.required_document.name}
                        </Typography>
                      </Box>

                      {!docStatus.submission && (
                        <Box mb={1}>
                          <Chip
                            size="small"
                            color="error"
                            label="Non déposé — document manquant"
                          />
                          <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                            {docStatus.required_document.document_type === "physical"
                              ? "Aucune vérification de remise papier enregistrée."
                              : "Aucun fichier reçu pour ce document."}
                          </Typography>
                        </Box>
                      )}

                      {docStatus.submission && (
                        <Box mb={1}>
                          <Box display="flex" alignItems="center" gap={1} flexWrap="wrap">
                            <Typography variant="body2">
                              Fichier: {docStatus.submission.filename}
                            </Typography>
                            <Button
                              size="small"
                              variant="outlined"
                              startIcon={<VisibilityIcon />}
                              onClick={() => handleDownloadDocument(docStatus.submission.id, docStatus.submission.filename)}
                            >
                              Voir
                            </Button>
                          </Box>
                          {docStatus.submission.naming_valid === false && (
                            <Alert severity="warning" sx={{ mt: 1 }}>
                              Nom non conforme: {docStatus.submission.naming_error}
                            </Alert>
                          )}
                          {docStatus.submission.integrity_ok === false && (
                            <Alert severity="error" sx={{ mt: 1 }}>
                              Intégrité compromise : le fichier a été modifié depuis son dépôt (SHA-256).
                            </Alert>
                          )}
                        </Box>
                      )}

                      {docStatus.submission && (
                        <Box display="flex" alignItems="center" gap={1} flexWrap="wrap">
                          {docStatus.verification ? (
                            <Chip
                              label={getVerificationStatusLabel(docStatus.verification.status)}
                              color={getVerificationStatusColor(docStatus.verification.status) as any}
                              size="small"
                            />
                          ) : (
                            <Chip
                              label="Non vérifié"
                              color="default"
                              size="small"
                            />
                          )}
                          {docStatus.verification?.comment && (
                            <Typography variant="body2" color="text.secondary">
                              {docStatus.verification.comment}
                            </Typography>
                          )}
                          <Button
                            size="small"
                            variant="outlined"
                            onClick={() => {
                              setSelectedDoc(docStatus);
                              setVerifyStatus(docStatus.verification?.status || "approved");
                              setVerifyComment(docStatus.verification?.comment || "");
                              setVerifyDialogOpen(true);
                            }}
                          >
                            {docStatus.verification ? "Modifier" : "Vérifier"}
                          </Button>
                        </Box>
                      )}
                    </Box>
                  ))}
                </Box>
              )}
            </DialogContent>
          </Dialog>

          {/* Verification Dialog - Style cohérent */}
          <Dialog
            open={verifyDialogOpen}
            onClose={() => setVerifyDialogOpen(false)}
            maxWidth="sm"
            fullWidth
            PaperProps={{ sx: { borderRadius: 3 } }}
          >
            <DialogTitle sx={{ fontWeight: "bold" }}>Vérifier le document</DialogTitle>

            <DialogContent>
              <Box mt={2}>
                <Box display="flex" justifyContent="space-between" alignItems="center" mb={2}>
                  <Typography fontWeight="bold">
                    {selectedDoc?.required_document.name}
                  </Typography>
                  {selectedDoc?.submission && (
                    <Button
                      size="small"
                      variant="outlined"
                      startIcon={<VisibilityIcon />}
                      onClick={() =>
                        handleDownloadDocument(
                          selectedDoc.submission.id,
                          selectedDoc.submission.filename
                        )
                      }
                    >
                      Voir le document
                    </Button>
                  )}
                </Box>

                {selectedDoc?.submission && (
                  <Typography variant="body2" color="text.secondary" mb={2}>
                    Fichier : {selectedDoc.submission.filename}
                  </Typography>
                )}

                <FormControl fullWidth sx={{ mb: 2 }}>
                  <InputLabel>Statut</InputLabel>
                  <Select
                    value={verifyStatus}
                    label="Statut"
                    onChange={(e) => setVerifyStatus(e.target.value)}
                  >
                    <MenuItem value="approved">Conforme</MenuItem>
                    <MenuItem value="rejected">Rejeté</MenuItem>
                    <MenuItem value="needs_revision">À corriger (l'étudiant doit reprendre)</MenuItem>
                  </Select>
                </FormControl>

                <TextField
                  fullWidth
                  multiline
                  rows={3}
                  label="Commentaire"
                  value={verifyComment}
                  onChange={(e) => setVerifyComment(e.target.value)}
                />
              </Box>
            </DialogContent>

            <DialogActions sx={{ p: 3 }}>
              <Button onClick={() => setVerifyDialogOpen(false)}>Annuler</Button>
              <Button variant="contained" onClick={handleVerifyDocument} sx={{ borderRadius: 2 }}>
                Valider
              </Button>
            </DialogActions>
          </Dialog>
      </Box>

      {/* Create/Edit Campaign Dialog - Style cohérent */}
      <Dialog
        open={campaignDialogOpen}
        onClose={() => setCampaignDialogOpen(false)}
        maxWidth="md"
        fullWidth
        PaperProps={{ sx: { borderRadius: 3 } }}
      >
        <DialogTitle sx={{ fontWeight: "bold" }}>
          {editMode ? "Modifier la Session" : "Nouvelle Session"}
        </DialogTitle>

        <DialogContent>
          <Box mt={2}>
            <TextField
              fullWidth
              label="Titre"
              value={formData.title}
              onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              sx={{ mb: 2 }}
            />

            <TextField
              fullWidth
              multiline
              rows={2}
              label="Description"
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              sx={{ mb: 2 }}
            />

            <Grid container spacing={2}>
              <Grid size={{ xs: 6 }}>
                <TextField
                  fullWidth
                  type="date"
                  label="Date de début"
                  InputLabelProps={{ shrink: true }}
                  value={formData.start_date}
                  onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
                />
              </Grid>
              <Grid size={{ xs: 6 }}>
                <TextField
                  fullWidth
                  type="date"
                  label="Date de fin"
                  InputLabelProps={{ shrink: true }}
                  value={formData.end_date}
                  onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
                />
              </Grid>
            </Grid>

            <Grid container spacing={2} sx={{ mt: 1 }}>
              <Grid size={{ xs: 12, md: 6 }}>
                <FormControl fullWidth>
                  <InputLabel>Filières ciblées</InputLabel>
                  <Select
                    multiple
                    value={formData.filieres}
                    label="Filières ciblées"
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        filieres: typeof e.target.value === "string"
                          ? e.target.value.split(",")
                          : (e.target.value as string[]),
                      })
                    }
                    renderValue={(selected) =>
                      (selected as string[])
                        .map((v) => FILIERES.find((f) => f.value === v)?.label ?? v)
                        .join(", ")
                    }
                  >
                    {FILIERES.map((f) => (
                      <MenuItem key={f.value} value={f.value}>
                        {f.label}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
                <Typography variant="caption" color="text.secondary">
                  Laissez vide pour cibler toutes les filières
                </Typography>
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <FormControl fullWidth>
                  <InputLabel>Niveaux ciblés</InputLabel>
                  <Select
                    multiple
                    value={formData.semestres}
                    label="Niveaux ciblés"
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        semestres: typeof e.target.value === "string"
                          ? e.target.value.split(",")
                          : (e.target.value as string[]),
                      })
                    }
                    renderValue={(selected) =>
                      (selected as string[])
                        .map((v) => NIVEAUX.find((n) => n.value === v)?.label ?? v)
                        .join(", ")
                    }
                  >
                    {NIVEAUX.map((n) => (
                      <MenuItem key={n.value} value={n.value}>
                        {n.label}
                      </MenuItem>
                    ))}
                  </Select>
                </FormControl>
                <Typography variant="caption" color="text.secondary">
                  Laissez vide pour cibler tous les niveaux
                </Typography>
              </Grid>
            </Grid>

            <Divider sx={{ my: 3 }} />

            <Typography variant="h6" mb={2}>
              Documents Requis
            </Typography>

            {formData.required_documents.map((doc, index) => (
              <Box
                key={index}
                sx={{
                  p: 2,
                  mb: 2,
                  border: "1px solid #e0e0e0",
                  borderRadius: 2,
                  transition: "all 0.2s ease-in-out",
                  "&:hover": {
                    borderColor: "#1976d2",
                    backgroundColor: "#F9FAFB",
                  },
                }}
              >
                <Grid container spacing={2}>
                  <Grid size={{ xs: 12, md: 6 }}>
                    <TextField
                      fullWidth
                      label="Nom du document"
                      value={doc.name}
                      onChange={(e) => updateRequiredDocument(index, "name", e.target.value)}
                    />
                  </Grid>
                  <Grid size={{ xs: 12, md: 6 }}>
                    <FormControl fullWidth>
                      <InputLabel>Type</InputLabel>
                      <Select
                        value={doc.document_type}
                        label="Type"
                        onChange={(e) =>
                          updateRequiredDocument(index, "document_type", e.target.value)
                        }
                      >
                        <MenuItem value="digital">En ligne</MenuItem>
                        <MenuItem value="physical">Papier</MenuItem>
                        <MenuItem value="both">En ligne + Papier</MenuItem>
                      </Select>
                    </FormControl>
                  </Grid>
                  <Grid size={{ xs: 12 }}>
                    <TextField
                      fullWidth
                      label="Description"
                      value={doc.description}
                      onChange={(e) =>
                        updateRequiredDocument(index, "description", e.target.value)
                      }
                    />
                  </Grid>
                </Grid>

                <Box mt={2} display="flex" justifyContent="flex-end">
                  <Button
                    size="small"
                    color="error"
                    onClick={() => removeRequiredDocument(index)}
                  >
                    Supprimer
                  </Button>
                </Box>
              </Box>
            ))}

            <Button
              variant="outlined"
              startIcon={<AddIcon />}
              onClick={addRequiredDocument}
              fullWidth
            >
              Ajouter un document
            </Button>
          </Box>
        </DialogContent>

        <DialogActions sx={{ p: 3 }}>
          <Button onClick={() => setCampaignDialogOpen(false)}>Annuler</Button>
          <Button
            variant="contained"
            onClick={editMode ? handleUpdateCampaign : handleCreateCampaign}
            sx={{ borderRadius: 2 }}
          >
            {editMode ? "Modifier" : "Créer"}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

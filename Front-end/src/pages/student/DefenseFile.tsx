import { useState, useEffect } from "react";
import {
  Box,
  Card,
  CardContent,
  Typography,
  Button,
  Chip,
  Grid,
  Stack,
  Divider,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Alert,
  CircularProgress,
  IconButton,
  List,
  ListItem,
  ListItemText,
  Badge,
  TextField,
} from "@mui/material";
import CloudUploadIcon from "@mui/icons-material/CloudUpload";
import NotificationsIcon from "@mui/icons-material/Notifications";
import CloseIcon from "@mui/icons-material/Close";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import VisibilityIcon from "@mui/icons-material/Visibility";
import DescriptionIcon from "@mui/icons-material/Description";
import FolderIcon from "@mui/icons-material/Folder";
import { defenseService } from "../../services/defenseService";
import { getStatusColor, getStatusLabel } from "../../utils/defenseUtils";

interface DocumentSubmission {
  id: number;
  filename: string;
  uploaded_at: string | null;
  naming_valid: boolean | null;
  batch_id?: string | null;
}

interface RequiredDocument {
  id: number;
  name: string;
  description: string;
  document_type: "digital" | "physical" | "both";
  is_required: boolean;
  submission: DocumentSubmission | null;
  verification_status: string | null;
  verification_comment?: string | null;
}

interface Campaign {
  id: number;
  title: string;
  description: string;
  start_date: string;
  end_date: string;
  required_documents: RequiredDocument[];
  defense_file_status: string | null;
  defense_file_id: number | null;
  is_expired: boolean;
}

interface Notification {
  id: number;
  title: string;
  message: string;
  notification_type: string;
  is_read: boolean;
  created_at: string;
}

export default function StudentDefenseFile() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [selectedCampaign, setSelectedCampaign] = useState<Campaign | null>(null);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState<RequiredDocument | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<{ success: boolean; message: string } | null>(null);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState<number | null>(null);
  const [deletingBatch, setDeletingBatch] = useState<string | null>(null);
  const [rapportTitre, setRapportTitre] = useState("");
  const [rapportFile, setRapportFile] = useState<File | null>(null);
  const [rapportUploading, setRapportUploading] = useState(false);
  const [rapportResult, setRapportResult] = useState<{ success: boolean; message: string } | null>(null);
  const [zipDialogOpen, setZipDialogOpen] = useState(false);
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [zipUploading, setZipUploading] = useState(false);
  const [zipResult, setZipResult] = useState<{ success: boolean; message: string } | null>(null);

  useEffect(() => {
    fetchCampaigns();
    fetchNotifications();
  }, []);

  const fetchCampaigns = async () => {
    try {
      const data = await defenseService.getStudentCampaigns();
      setCampaigns(data);
    } catch (error) {
      console.error("Error fetching campaigns:", error);
    } finally {
      setLoading(false);
    }
  };

  const fetchNotifications = async () => {
    try {
      const data = await defenseService.getNotifications();
      setNotifications(data);
    } catch (error) {
      console.error("Error fetching notifications:", error);
    }
  };

  const handleUploadClick = (doc: RequiredDocument, campaign: Campaign) => {
    if (doc.document_type === "physical") {
      alert("Ce document doit être remis en papier au coordonnateur de votre filière.");
      return;
    }
    setSelectedCampaign(campaign);
    setSelectedDoc(doc);
    setUploadDialogOpen(true);
    setFile(null);
    setUploadResult(null);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!file || !selectedDoc || !selectedCampaign) return;

    setUploading(true);
    setUploadResult(null);

    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("required_document_id", selectedDoc.id.toString());

      const res = await defenseService.submitDocument(selectedCampaign.id, formData);
      const data = await res.json();

      if (res.ok) {
        setUploadResult({
          success: true,
          message: "Document déposé avec succès"
        });
        fetchCampaigns();
        setTimeout(() => {
          setUploadDialogOpen(false);
          setFile(null);
          setUploadResult(null);
        }, 2000);
      } else {
        setUploadResult({ success: false, message: data.error || "Erreur lors du dépôt" });
      }
    } catch (error) {
      setUploadResult({ success: false, message: "Erreur de connexion" });
    } finally {
      setUploading(false);
    }
  };

  const handleViewDocument = async (submissionId: number, filename?: string) => {
    try {
      const res = await defenseService.downloadDocument(submissionId);
      if (!res.ok) {
        alert("Document introuvable sur le serveur");
        return;
      }
      const contentType = res.headers.get('content-type') || 'application/pdf';
      const blob = await res.blob();
      const url = URL.createObjectURL(new Blob([blob], { type: contentType }));
      window.open(url, "_blank");
    } catch {
      alert("Erreur de connexion");
    }
  };

  const handleDeleteDocument = async (campaignId: number, submissionId: number) => {
    if (!window.confirm("Supprimer ce document ? Cette action est définitive et possible uniquement avant la date limite de dépôt. Vous pourrez déposer un nouveau fichier ensuite.")) return;
    setDeleting(submissionId);
    try {
      const res = await defenseService.deleteDocument(campaignId, submissionId);
      const data = await res.json();
      if (res.ok) {
        fetchCampaigns();
      } else {
        alert(data.error || "Erreur lors de la suppression");
      }
    } catch {
      alert("Erreur de connexion");
    } finally {
      setDeleting(null);
    }
  };

  const handleDeleteCampaignZips = async (campaignId: number, batches: [string, number][]) => {
    const total = batches.reduce((sum, [, count]) => sum + count, 0);
    if (!window.confirm(`Supprimer les ${total} fichier(s) des ZIP déposés ? Cette action est définitive et possible uniquement avant la date limite de dépôt. Vous pourrez déposer un nouveau ZIP ensuite.`)) return;
    setDeletingBatch("all");
    try {
      for (const [batchId] of batches) {
        const res = await defenseService.deleteZipBatch(campaignId, batchId);
        if (!res.ok) {
          const data = await res.json();
          alert(data.error || "Erreur lors de la suppression du ZIP");
          break;
        }
      }
      fetchCampaigns();
    } catch {
      alert("Erreur de connexion");
    } finally {
      setDeletingBatch(null);
    }
  };

  const handleRapportUpload = async () => {
    if (!rapportFile || !rapportTitre) {
      alert("Veuillez sélectionner un fichier PDF et entrer un titre");
      return;
    }
    setRapportUploading(true);
    setRapportResult(null);
    try {
      const form = new FormData();
      form.append("file", rapportFile);
      form.append("titre", rapportTitre);
      const res = await fetch("http://localhost:5000/api/v1/rapports/upload", {
        method: "POST",
        headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
        body: form,
      });
      const data = await res.json();
      if (res.ok) {
        setRapportResult({ success: true, message: "Rapport déposé et certifié avec succès !" });
        setRapportFile(null);
        setRapportTitre("");
      } else {
        setRapportResult({ success: false, message: data.error || "Erreur lors du dépôt" });
      }
    } catch {
      setRapportResult({ success: false, message: "Erreur de connexion au serveur" });
    } finally {
      setRapportUploading(false);
    }
  };

  const handleZipUpload = async () => {
    if (!zipFile || !selectedCampaign) {
      alert("Veuillez sélectionner un fichier ZIP");
      return;
    }
    setZipUploading(true);
    setZipResult(null);
    try {
      const form = new FormData();
      form.append("file", zipFile);
      const res = await defenseService.submitZip(selectedCampaign.id, form);
      const data = await res.json();
      if (res.ok) {
        const parts: string[] = [];
        parts.push(`${data.matched_count ?? 0} document(s) enregistré(s)`);
        if (data.files_missing?.length > 0) {
          parts.push(`manquants: ${data.files_missing.join(", ")}`);
        }
        if (data.files_unmatched?.length > 0) {
          parts.push(`Non reconnus (non déposés): ${data.files_unmatched.join(", ")}`);
        }
        if (data.naming_warnings?.length > 0) {
          parts.push(`⚠ nommage: ${data.naming_warnings.join(" | ")}`);
        }
        setZipResult({
          success: (data.matched_count ?? 0) > 0,
          message: `ZIP traité. ${parts.join(". ")}`
        });
        fetchCampaigns();
        // Fermer le dialog après 2 secondes pour laisser voir le message
        setTimeout(() => {
          setZipDialogOpen(false);
          setZipFile(null);
          setZipResult(null);
        }, 2000);
      } else {
        setZipResult({ success: false, message: data.error || "Erreur lors du dépôt ZIP" });
      }
    } catch {
      setZipResult({ success: false, message: "Erreur de connexion" });
    } finally {
      setZipUploading(false);
    }
  };

  const markNotificationRead = async (notificationId: number) => {
    try {
      await defenseService.markNotificationRead(notificationId);
      fetchNotifications();
    } catch (error) {
      console.error("Error marking notification as read:", error);
    }
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" mt={4}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box>
      {/* Header - Style cohérent avec dashboard */}
      <Box mb={4} sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        <FolderIcon sx={{ fontSize: 40, color: "primary.main" }} />

        <Box>
          <Typography variant="h4" fontWeight="bold">
            Dossier de Soutenance
          </Typography>

          <Typography color="text.secondary">
            Gérez vos documents de soutenance de stage
          </Typography>
        </Box>

        <Box sx={{ flexGrow: 1 }} />
      </Box>

      {/* Campaigns List - Style cohérent avec dashboard */}
      {campaigns.length === 0 ? (
        <Alert severity="info" sx={{ borderRadius: 3 }}>
          Aucune session de dépôt active pour le moment.
        </Alert>
      ) : (
        <Grid container spacing={3}>
          {campaigns.map((campaign) => {
            const expired = !!campaign.is_expired;
            const dossierValidated = campaign.defense_file_status === "validated";
            const endDateLabel = campaign.end_date
              ? new Date(campaign.end_date + "T00:00:00").toLocaleDateString("fr-FR")
              : "";
            // Lots ZIP déposés pour cette campagne
            const zipBatches = new Map<string, number>();
            let zipHasApproved = false;
            campaign.required_documents.forEach((d) => {
              const b = d.submission?.batch_id;
              if (!b) return;
              zipBatches.set(b, (zipBatches.get(b) || 0) + 1);
              if (d.verification_status === "approved") zipHasApproved = true;
            });
            return (
            <Grid size={{ xs: 12 }} key={campaign.id}>
              <Box sx={{ backgroundColor: "#F5F6F8", borderRadius: 3, p: 2, borderTop: "2px solid #000", borderBottom: "2px solid #000" }}>
                <Card sx={{ borderRadius: 2 }}>
                  <CardContent>
                  <Box
                    display="flex"
                    justifyContent="space-between"
                    alignItems="flex-start"
                    mb={2}
                  >
                    <Box>
                      <Typography variant="h6" fontWeight="bold">
                        {campaign.title}
                      </Typography>
                      <Typography color="text.secondary" variant="body2">
                        {new Date(campaign.start_date).toLocaleDateString()} -{" "}
                        {new Date(campaign.end_date).toLocaleDateString()}
                        {expired ? " (Terminé)" : " (En cours)"}
                      </Typography>
                    </Box>

                    <Box display="flex" gap={1}>
                      {campaign.defense_file_status && (
                        <Chip
                          label={getStatusLabel(campaign.defense_file_status)}
                          color={getStatusColor(campaign.defense_file_status) as any}
                        />
                      )}
                      {expired && (
                        <Chip label="Dépôt clos" color="error" variant="outlined" />
                      )}
                      {!expired && !dossierValidated && (
                      <Button
                        variant="outlined"
                        size="small"
                        onClick={() => {
                          setSelectedCampaign(campaign);
                          setZipDialogOpen(true);
                        }}
                        startIcon={<CloudUploadIcon />}
                      >
                        Déposer ZIP
                      </Button>
                      )}
                      {zipBatches.size > 0 && !expired && !dossierValidated && !zipHasApproved && (
                        <IconButton
                          color="error"
                          size="small"
                          title="Supprimer le(s) ZIP déposé(s)"
                          disabled={deletingBatch !== null}
                          onClick={() => handleDeleteCampaignZips(campaign.id, [...zipBatches.entries()])}
                        >
                          {deletingBatch ? <CircularProgress size={18} /> : <DeleteOutlineIcon fontSize="small" />}
                        </IconButton>
                      )}
                    </Box>
                  </Box>

                  {dossierValidated && (
                    <Alert severity="success" sx={{ mb: 2, borderRadius: 2 }}>
                      <Typography variant="body2" fontWeight="bold">
                        Dossier validé par l'administration
                      </Typography>
                      <Typography variant="body2">
                        Tous vos documents ont été approuvés. Il est impossible de
                        remplacer, modifier ou supprimer un document de ce dossier.
                        Contactez l'administration si vous devez le modifier.
                      </Typography>
                    </Alert>
                  )}

                  {expired && !dossierValidated && (
                    <Alert severity="warning" sx={{ mb: 2, borderRadius: 2 }}>
                      <Typography variant="body2" fontWeight="bold">
                        Date limite de dépôt dépassée ({endDateLabel})
                      </Typography>
                      <Typography variant="body2">
                        La période de dépôt est terminée. Vous ne pouvez plus déposer,
                        remplacer ni supprimer de documents pour cette session.
                        Vos documents déposés restent consultables ci-dessous.
                      </Typography>
                    </Alert>
                  )}

                  {campaign.description && (
                    <Typography variant="body2" color="text.secondary" mb={2}>
                      {campaign.description}
                    </Typography>
                  )}

                  <Divider sx={{ my: 2 }} />

                  <Typography variant="subtitle1" fontWeight="bold" mb={2}>
                    Documents requis ({campaign.required_documents.length})
                  </Typography>

                  {/* Indicateur de complétude détaillé */}
                  <Box sx={{ mb: 3, p: 2, backgroundColor: "#F5F5F5", borderRadius: 2 }}>
                    <Typography variant="subtitle2" fontWeight="bold" mb={1}>
                      Statut du dossier
                    </Typography>
                    <Box display="flex" gap={2} flexWrap="wrap">
                      <Chip
                        label={`${campaign.required_documents.filter(d => d.submission).length}/${campaign.required_documents.length} documents déposés`}
                        color={campaign.required_documents.filter(d => d.submission).length === campaign.required_documents.length ? "success" : "warning"}
                        size="small"
                      />
                      {campaign.required_documents.filter(d => !d.submission).length > 0 && (
                        <Chip
                          label={`Manque: ${campaign.required_documents.filter(d => !d.submission).map(d => d.name).join(", ")}`}
                          color="error"
                          size="small"
                          variant="outlined"
                        />
                      )}
                      {campaign.defense_file_status === "complete" && (
                        <Chip label="Dossier complet" color="success" size="small" />
                      )}
                      {campaign.defense_file_status === "incomplete" && (
                        <Chip label="Dossier incomplet" color="warning" size="small" />
                      )}
                    </Box>
                  </Box>

                  <Stack spacing={2}>
                    {campaign.required_documents.map((doc) => (
                      <Box
                        key={doc.id}
                        sx={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          p: 2,
                          backgroundColor: "#F9FAFB",
                          borderRadius: 2,
                        }}
                      >
                        <Box>
                          <Typography fontWeight="bold">{doc.name}</Typography>
                          {doc.description && (
                            <Typography variant="body2" color="text.secondary">
                              {doc.description}
                            </Typography>
                          )}
                          <Box mt={1} display="flex" gap={1} alignItems="center" flexWrap="wrap">
                            {doc.submission ? (
                              <>
                                <Chip
                                  size="small"
                                  label={doc.verification_status === "approved" ? "Conforme" :
                                         doc.verification_status === "rejected" ? "Rejeté" :
                                         doc.verification_status === "needs_revision" ? "À corriger" : "Non vérifié"}
                                  color={doc.verification_status === "approved" ? "success" :
                                         doc.verification_status === "rejected" ? "error" : "warning"}
                                />
                                <Typography variant="caption" color="text.secondary">
                                  {doc.submission.filename}
                                </Typography>
                                {doc.verification_status === "approved" && (
                                  <Typography variant="caption" color="success.main" fontWeight="bold">
                                    Validé par l'administration — non modifiable
                                  </Typography>
                                )}
                                {doc.verification_status === "needs_revision" && doc.verification_comment && (
                                  <Typography variant="caption" color="warning.main" display="block">
                                    Commentaire admin: {doc.verification_comment}
                                  </Typography>
                                )}
                                {doc.verification_status === "rejected" && doc.verification_comment && (
                                  <Typography variant="caption" color="error.main" display="block">
                                    Raison du rejet: {doc.verification_comment}
                                  </Typography>
                                )}
                                <IconButton
                                  size="small"
                                  color="primary"
                                  onClick={() => handleViewDocument(doc.submission!.id, doc.submission!.filename)}
                                  title="Voir le document déposé"
                                >
                                  <VisibilityIcon fontSize="small" />
                                </IconButton>
                              </>
                            ) : doc.document_type !== "physical" ? (
                              <Chip size="small" label="Non déposé" color="default" variant="outlined" />
                            ) : null}
                          </Box>
                        </Box>

                        {doc.document_type !== "physical" && !expired && !dossierValidated && (
                          <Stack direction="row" spacing={1}>
                            <Button
                              variant={doc.submission ? "outlined" : "contained"}
                              color={doc.submission ? "primary" : "inherit"}
                              startIcon={<CloudUploadIcon />}
                              onClick={() => handleUploadClick(doc, campaign)}
                              sx={{ borderRadius: 2 }}
                            >
                              {doc.submission ? "Remplacer" : "Déposer"}
                            </Button>
                            {doc.submission && doc.verification_status !== "approved" && (
                              <Button
                                variant="outlined"
                                color="error"
                                startIcon={<DeleteOutlineIcon />}
                                disabled={deleting === doc.submission.id}
                                onClick={() => handleDeleteDocument(campaign.id, doc.submission!.id)}
                                sx={{ borderRadius: 2 }}
                              >
                                {deleting === doc.submission.id ? "..." : "Supprimer"}
                              </Button>
                            )}
                          </Stack>
                        )}
                      </Box>
                    ))}
                  </Stack>
                </CardContent>
              </Card>
              </Box>
            </Grid>
            );
          })}
        </Grid>
      )}

      {/* Upload ZIP Dialog */}
      <Dialog
        open={zipDialogOpen}
        onClose={() => setZipDialogOpen(false)}
        maxWidth="sm"
        fullWidth
        PaperProps={{ sx: { borderRadius: 3 } }}
      >
        <DialogTitle sx={{ fontWeight: "bold" }}>
          Déposer un fichier ZIP
          <IconButton
            onClick={() => setZipDialogOpen(false)}
            sx={{ position: "absolute", right: 8, top: 8 }}
          >
            <CloseIcon />
          </IconButton>
        </DialogTitle>

        <DialogContent>
          <Box mt={2}>
            <Alert severity="info" sx={{ mb: 2, borderRadius: 2 }}>
              <Typography variant="body2" fontWeight="bold" mb={1}>
                Instructions pour le ZIP :
              </Typography>
              <Typography variant="body2" component="div">
                • Regroupez tous vos documents dans un seul fichier .zip
                • Les fichiers à l'intérieur doivent être au format : PDF uniquement
                • Chaque fichier est associé automatiquement au document requis selon son nom
                • Le fichier ZIP lui-même doit être nommé : <b>Nom_Prénom_Filière_Semestre.zip</b>
                <br />Exemple : <i>akouhan_imane_IL_S3.zip</i>
                • Le nom de chaque fichier doit contenir <b>tous les mots du nom du document requis</b>
                  (ex : « attestation_de_stage.pdf » → Attestation de stage,
                  « fiche_appreciation.pdf » → Fiche d'appréciation,
                  « convocation.pdf » → Convocation)
                • Le rapport peut aussi utiliser le format Nom_Prénom_Filière_Semestre.pdf
                • Les fichiers non reconnus ne sont pas déposés et sont listés dans le résultat
                • Un dossier (sous-dossier) à l'intérieur du ZIP est accepté
              </Typography>
            </Alert>

            <input
              type="file"
              accept=".zip"
              onChange={(e) => setZipFile(e.target.files?.[0] || null)}
              style={{ width: "100%" }}
            />

            {zipFile && (
              <Typography variant="body2" mt={2}>
                Fichier sélectionné: {zipFile.name}
              </Typography>
            )}

            {zipResult && (
              <Alert
                severity={zipResult.success ? "success" : "error"}
                sx={{ mt: 2, borderRadius: 2 }}
              >
                {zipResult.message}
              </Alert>
            )}
          </Box>
        </DialogContent>

        <DialogActions sx={{ p: 3 }}>
          <Button onClick={() => setZipDialogOpen(false)}>Annuler</Button>
          <Button
            variant="contained"
            onClick={handleZipUpload}
            disabled={!zipFile || zipUploading}
            sx={{ borderRadius: 2 }}
          >
            {zipUploading ? <CircularProgress size={20} /> : "Déposer le ZIP"}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Upload Dialog - Style cohérent */}
      <Dialog
        open={uploadDialogOpen}
        onClose={() => setUploadDialogOpen(false)}
        maxWidth="sm"
        fullWidth
        PaperProps={{ sx: { borderRadius: 3 } }}
      >
        <DialogTitle sx={{ fontWeight: "bold" }}>
          Déposer: {selectedDoc?.name}
          <IconButton
            onClick={() => setUploadDialogOpen(false)}
            sx={{ position: "absolute", right: 8, top: 8 }}
          >
            <CloseIcon />
          </IconButton>
        </DialogTitle>

        <DialogContent>
          <Box mt={2}>
            <input
              type="file"
              onChange={handleFileChange}
              accept=".pdf"
              style={{ width: "100%" }}
            />

            {file && (
              <Typography variant="body2" mt={2}>
                Fichier sélectionné: {file.name}
              </Typography>
            )}

            {uploadResult && (
              <Alert
                severity={uploadResult.success ? "success" : "error"}
                sx={{ mt: 2, borderRadius: 2 }}
              >
                {uploadResult.message}
              </Alert>
            )}

            <Alert severity="info" sx={{ mt: 2, borderRadius: 2 }}>
              Le nom du fichier doit contenir le nom du document (ex : « attestation_de_stage.pdf » → Attestation de stage)
            </Alert>
          </Box>
        </DialogContent>

        <DialogActions sx={{ p: 3 }}>
          <Button onClick={() => setUploadDialogOpen(false)}>Annuler</Button>
          <Button
            variant="contained"
            onClick={handleUpload}
            disabled={!file || uploading}
            sx={{ borderRadius: 2 }}
          >
            {uploading ? <CircularProgress size={20} /> : "Déposer"}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Notifications Dialog - Style cohérent */}
      <Dialog
        open={notificationsOpen}
        onClose={() => setNotificationsOpen(false)}
        maxWidth="md"
        fullWidth
        PaperProps={{ sx: { borderRadius: 3 } }}
      >
        <DialogTitle sx={{ fontWeight: "bold" }}>
          Notifications
          <IconButton
            onClick={() => setNotificationsOpen(false)}
            sx={{ position: "absolute", right: 8, top: 8 }}
          >
            <CloseIcon />
          </IconButton>
        </DialogTitle>

        <DialogContent>
          {notifications.length === 0 ? (
            <Typography color="text.secondary">
              Aucune notification
            </Typography>
          ) : (
            <List>
              {notifications.map((notification) => (
                <ListItem
                  key={notification.id}
                  onClick={() => markNotificationRead(notification.id)}
                  sx={{
                    backgroundColor: notification.is_read
                      ? "transparent"
                      : "#E3F2FD",
                    mb: 1,
                    borderRadius: 2,
                    cursor: "pointer",
                    transition: "all 0.2s ease-in-out",
                    "&:hover": {
                      backgroundColor: notification.is_read
                        ? "#F5F5F5"
                        : "#BBDEFB",
                    },
                  }}
                >
                  <ListItemText
                    primary={
                      <Box display="flex" alignItems="center" gap={1}>
                        <Typography fontWeight="bold">
                          {notification.title}
                        </Typography>
                        {!notification.is_read && (
                          <Chip size="small" label="Nouveau" color="primary" />
                        )}
                      </Box>
                    }
                    secondary={
                      <Box>
                        <Typography variant="body2">
                          {notification.message}
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {new Date(notification.created_at).toLocaleString()}
                        </Typography>
                      </Box>
                    }
                  />
                </ListItem>
              ))}
            </List>
          )}
        </DialogContent>
      </Dialog>
    </Box>
  );
}

import { useState, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import axios from "axios";
import {
  Box, Card, CardContent, Typography, Button, Stack,
  Chip, Alert, Grid, List, ListItem, ListItemText, Divider,
  LinearProgress, CircularProgress, FormControl, InputLabel, Select, MenuItem
} from "@mui/material";
import PsychologyIcon from "@mui/icons-material/Psychology";
import { juryCopilotAsync, getTaskStatus } from "../../api/ai";
import { PageHeader } from "../../components/PageHeader";
import { pageStyles } from "../../theme/pageStyles";

export default function JuryCopilot() {
  const [searchParams] = useSearchParams();
  const [rapportId, setRapportId] = useState("");
  const [juryReports, setJuryReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<any>(null);
  const [taskId, setTaskId] = useState<string | null>(null);
  const [taskStatus, setTaskStatus] = useState<string>("pending");
  const [progress, setProgress] = useState(0);

  // Charger les rapports assignés au jury + pré-sélection via ?rapport_id=
  useEffect(() => {
    const preset = searchParams.get("rapport_id");
    if (preset) setRapportId(preset);
    (async () => {
      try {
        const token = localStorage.getItem("token");
        const res = await axios.get("http://localhost:5000/api/jury/reports", {
          headers: { Authorization: `Bearer ${token}` }
        });
        setJuryReports(res.data || []);
      } catch (e) {
        console.error("Erreur chargement rapports jury:", e);
      }
    })();
  }, [searchParams]);

  // Au montage : reprendre une éventuelle analyse en cours (navigation pendant le traitement)
  useEffect(() => {
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key && key.startsWith("copilot_task_")) {
        const savedRapportId = key.replace("copilot_task_", "");
        const savedTaskId = localStorage.getItem(key);
        if (savedTaskId) {
          setRapportId(savedRapportId);
          setTaskId(savedTaskId);
          setTaskStatus("pending");
          setLoading(true);
          setProgress(10);
          return;
        }
      }
    }
  }, []);

  // Polling pour suivre l'avancement de la tâche asynchrone
  useEffect(() => {
    if (!taskId || taskStatus === "completed" || taskStatus === "error") {
      return;
    }

    const interval = setInterval(async () => {
      try {
        const res = await getTaskStatus(taskId);
        const task = res.data.task;
        setTaskStatus(task.status);
        
        // Calculer la progression approximative
        if (task.status === "processing") {
          setProgress(prev => Math.min(prev + 10, 90));
        } else if (task.status === "completed") {
          setProgress(100);
        }

        if (task.status === "completed" && task.result) {
          setResult(task.result);
          setLoading(false);
          setTaskId(null);
          setTaskStatus("completed");
          setProgress(0);
          localStorage.removeItem(`copilot_task_${rapportId}`);
        } else if (task.status === "error") {
          setError(task.error || "Erreur lors de l'analyse");
          setLoading(false);
          setTaskId(null);
          setTaskStatus("error");
          setProgress(0);
          localStorage.removeItem(`copilot_task_${rapportId}`);
        }
      } catch (e) {
        console.error("Erreur polling:", e);
      }
    }, 2000); // Vérifier toutes les 2 secondes

    return () => clearInterval(interval);
  }, [taskId, taskStatus]);

  const handleRun = async () => {
    const id = Number(rapportId);
    if (!id) {
      setError("Veuillez saisir l'ID du rapport à analyser.");
      return;
    }
    
    setLoading(true);
    setError("");
    setResult(null);
    setProgress(0);
    setTaskStatus("pending");

    try {
      // Utiliser la version asynchrone
      const res = await juryCopilotAsync(id);
      const { task_id } = res.data;
      
      setTaskId(task_id);
      setTaskStatus("pending");
      localStorage.setItem(`copilot_task_${id}`, task_id);
      
    } catch (e: any) {
      setError(e?.response?.data?.error || "Erreur lors de l'exécution du CoPilot.");
      setLoading(false);
    }
  };

  const audit = result?.audit_conformite;
  const questions = result?.questions_recommandees || [];

  return (
    <Box>
      <PageHeader
        icon={<PsychologyIcon />}
        title="Mes évaluations — CoPilot IA"
        subtitle="Analysez un mémoire déposé : questions techniques suggérées, mots-clés et score de conformité académique."
      />

      <Card sx={{ mb: 3, ...pageStyles.card }}>
        <CardContent>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={2} alignItems={{ sm: "center" }}>
            <FormControl size="small" sx={{ minWidth: 380 }}>
              <InputLabel>Rapport à analyser</InputLabel>
              <Select
                value={rapportId}
                label="Rapport à analyser"
                onChange={(e) => setRapportId(e.target.value as string)}
              >
                {juryReports.map((r) => (
                  <MenuItem key={r.id} value={String(r.id)}>
                    {r.student} — {r.title}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
            <Button 
              variant="contained" 
              onClick={handleRun} 
              disabled={loading} 
              sx={pageStyles.button}
              startIcon={loading ? <CircularProgress size={20} /> : null}
            >
              {loading ? "Analyse en cours..." : "Lancer le CoPilot"}
            </Button>
          </Stack>
          
          {/* Barre de progression pour l'analyse asynchrone */}
          {loading && taskId && (
            <Box sx={{ mt: 3 }}>
              <Typography variant="body2" color="text.secondary" gutterBottom>
                Analyse en cours... Vous pouvez continuer à naviguer sur la plateforme.
              </Typography>
              <LinearProgress 
                variant="determinate" 
                value={progress} 
                sx={{ height: 8, borderRadius: 4 }}
              />
              <Typography variant="caption" color="text.secondary">
                {taskStatus === "pending" ? "En attente..." : 
                 taskStatus === "processing" ? `Analyse en cours... ${progress}%` :
                 taskStatus === "completed" ? "Terminé !" : "Erreur"}
              </Typography>
            </Box>
          )}
          
          {error && <Alert severity="error" sx={{ mt: 2, ...pageStyles.alert }}>{error}</Alert>}
        </CardContent>
      </Card>

      {result && (
        <Grid container spacing={3}>
          <Grid size={{md: 7}}>
            <Card sx={pageStyles.card}>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Questions techniques recommandées — {result.titre || `Rapport #${result.rapport_id}`}
                </Typography>
                {questions.length === 0 && (
                  <Typography color="text.secondary">Aucune question générée.</Typography>
                )}
                <List dense>
                  {questions.map((q: any, i: number) => (
                    <Box key={i}>
                      <ListItem alignItems="flex-start">
                        <ListItemText
                          primary={`${i + 1}. ${typeof q === "string" ? q : q.question || q.title || JSON.stringify(q)}`}
                          secondary={
                            typeof q === "object"
                              ? [q.category && `${q.difficulty ? q.difficulty + " — " : ""}${q.category}`, q.expected_aspect].filter(Boolean).join(" — ")
                              : undefined
                          }
                        />
                      </ListItem>
                      {i < questions.length - 1 && <Divider component="li" />}
                    </Box>
                  ))}
                </List>
              </CardContent>
            </Card>
          </Grid>

          <Grid size={{md: 5}}>
            <Stack spacing={2}>
              {result.keywords?.length > 0 && (
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>Mots-clés extraits</Typography>
                    <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                      {result.keywords.map((k: string, i: number) => (
                        <Chip key={i} label={k} size="small" variant="outlined" />
                      ))}
                    </Stack>
                  </CardContent>
                </Card>
              )}

              {audit && (
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>Audit de conformité académique</Typography>
                    <Typography variant="h4" color="primary" fontWeight="bold">
                      {audit.score ?? audit.conformity_score ?? "-"}/100
                    </Typography>
                    {audit.recommendations?.map((r: string, i: number) => (
                      <Typography key={i} variant="body2" sx={{ mt: 0.5 }}>• {r}</Typography>
                    ))}
                    {audit.checklist?.filter((c: any) => !c.passed).map((c: any, i: number) => (
                      <Alert key={i} severity="warning" sx={{ mt: 1 }}>
                        Section manquante : {c.label}
                      </Alert>
                    ))}
                  </CardContent>
                </Card>
              )}
            </Stack>
          </Grid>
        </Grid>
      )}
    </Box>
  );
}

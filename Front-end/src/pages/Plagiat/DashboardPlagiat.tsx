import { useState, useEffect } from "react"
import { useNavigate } from "react-router-dom"
import axios from "axios"
import {
  Eye,
  Search,
  CheckCircle2,
  AlertTriangle,
  PlayCircle,
  RefreshCw,
} from "lucide-react"

import {
  Box,
  Card,
  Chip,
  Grid,
  Table,
  Paper,
  Stack,
  Select,
  Divider,
  TableRow,
  MenuItem,
  useTheme,
  TextField,
  TableBody,
  TableCell,
  TableHead,
  CardHeader,
  Typography,
  InputLabel,
  IconButton,
  CardContent,
  FormControl,
  TableContainer,
  InputAdornment,
  TablePagination,
  Button,
  CircularProgress,
  Alert,
  Snackbar,
} from "@mui/material"
import { pollTaskResult } from "../../utils/asyncTask"

// Interface pour la structure des données reçues du backend
interface AnalysisData {
  id: number | null  // Can be null for reports without analysis
  rapportId: number  // Always present
  analyzedAt: string | null
  juryAssigned: string[]
  level: string
  originalityScore: number
  rapportName: string
  riskLevel: 'low' | 'medium' | 'high' | 'none' | string
  similarityScore: number
  sourcesCount: number
  specialty: string
  status: 'pending' | 'completed' | string
  studentId: number
  studentMatricule: string
  studentName: string
  studentPrenom: string
  totalMatches: number
}

// Interface pour la structure utilisée dans le composant React
interface MappedAnalysis {
  id: number | null  // Can be null for reports without analysis
  rapportId: number  // Always present
  studentName: string
  studentMatricule: string
  specialty: string
  level: string
  similarityScore: number
  originalityScore: number
  riskLevel: 'low' | 'medium' | 'high' | 'none' | string
  analyzedAt: string | null
  rapportName: string
  juryAssigned: string[]
  status: 'pending' | 'completed' | string
}


export function DashboardPlagiat() {
  const navigate = useNavigate()
  const theme = useTheme()

  const [analyses, setAnalyses] = useState<MappedAnalysis[]>([])
  const [search, setSearch] = useState("")
  const [filterRisk, setFilterRisk] = useState("all")

  // Pagination
  const [page, setPage] = useState(0)
  const [rowsPerPage, setRowsPerPage] = useState(10)

  // Auto-analyze state
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [analyzingId, setAnalyzingId] = useState<number | null>(null)
  const [analyzingProgress, setAnalyzingProgress] = useState<{ current: number; total: number } | null>(null)
  const [showSuccess, setShowSuccess] = useState(false)
  const [analyzeError, setAnalyzeError] = useState<string | null>(null)
  const [rowErrors, setRowErrors] = useState<Record<number, string>>({})

  // Fetch data from backend
  useEffect(() => {
    fetchAnalyses()
  }, [])

  // Fonction utilitaire : lance l'analyse batch et suit la progression en direct
  const runBatchAnalysis = async (endpoint: string, label: string) => {
    setIsAnalyzing(true)
    setAnalyzeError(null)
    setRowErrors({})
    setAnalyzingProgress({ current: 0, total: analyses.length })

    // Rafraîchit le dashboard toutes les 15s pour voir les résultats au fur et à mesure
    const progressInterval = setInterval(async () => {
      try {
        const fresh = await fetchAnalyses()
        if (fresh) {
          const done = fresh.filter((a) => a.status === 'completed').length
          setAnalyzingProgress({ current: done, total: fresh.length })
        }
      } catch (e) {
        console.warn("Refresh progression impossible:", e)
      }
    }, 15000)

    try {
      const response = await axios.post(`http://localhost:5000${endpoint}`)

      // Analyse en tâche de fond : on poll jusqu'à la fin (peut durer plusieurs minutes)
      const ack = response.data
      if (ack?.task_id) {
        const result = await pollTaskResult(ack.task_id)
        if (result?.status === "error" || result?.error) {
          throw new Error(result?.error || result?.message || "Erreur lors de l'analyse")
        }
      }

      setShowSuccess(true)
      await fetchAnalyses()
    } catch (error: any) {
      console.error(`Erreur lors de ${label}:`, error)
      setAnalyzeError(error?.message || error?.response?.data?.message || "Erreur lors de l'analyse")
    } finally {
      clearInterval(progressInterval)
      setIsAnalyzing(false)
      setAnalyzingProgress(null)
    }
  }

  // Function to trigger automatic analysis of all pending reports
  const handleAutoAnalyze = async () => {
    if (analyses.length === 0) {
      setAnalyzeError("Aucun rapport à analyser")
      return
    }
    await runBatchAnalysis("/api/plagiat/analyze_all", "Analyse automatique")
  }

  // Function to re-analyze a single report
  const handleReanalyze = async (rapportId: number) => {
    setAnalyzingId(rapportId)
    setRowErrors(prev => ({ ...prev, [rapportId]: "" }))

    try {
      const response = await axios.post(
        `http://localhost:5000/api/plagiat/analyze/${rapportId}`,
        { force: true }
      )

      const ack = response.data
      if (ack?.task_id) {
        const result = await pollTaskResult(ack.task_id)
        if (result?.status === "error" || result?.error) {
          throw new Error(result?.error || result?.message || "Erreur lors de l'analyse")
        }
      }

      // Refresh la liste après analyse
      await fetchAnalyses()
      setShowSuccess(true)
    } catch (error: any) {
      console.error(`Erreur lors de la ré-analyse du rapport ${rapportId}:`, error)
      setRowErrors(prev => ({ ...prev, [rapportId]: error?.message || "Erreur" }))
    } finally {
      setAnalyzingId(null)
    }
  }

  const handleReanalyzeAll = async () => {
    if (analyses.length === 0) return
    await runBatchAnalysis("/api/plagiat/analyze_all", "Relance de l'analyse")
  }

  const fetchAnalyses = async (): Promise<MappedAnalysis[] | null> => {
    try {
      const response = await axios.get<AnalysisData[]>(
        "http://localhost:5000/api/plagiat/dashboard"
      )

      const mapped: MappedAnalysis[] = response.data.map((a: AnalysisData) => ({
        id: a.id,
        rapportId: a.rapportId,
        studentName: `${a.studentPrenom} ${a.studentName}`,
        studentMatricule: a.studentMatricule,
        specialty: a.specialty,
        level: a.level,
        similarityScore: a.similarityScore || 0,
        originalityScore: a.originalityScore || 0,
        riskLevel: a.riskLevel?.toLowerCase() || 'none',
        analyzedAt: a.analyzedAt,
        rapportName: a.rapportName,
        juryAssigned: a.juryAssigned || [],
        status: a.status || 'pending',
      }))
      setAnalyses(mapped)
      return mapped
    } catch (error) {
      console.error("Erreur lors de la récupération des analyses :", error)
      return null
    }
  }

  // Filtering
  const filteredAnalyses = analyses.filter((analysis) => {
    const matchesSearch =
      analysis.studentName.toLowerCase().includes(search.toLowerCase()) ||
      analysis.studentMatricule.includes(search) ||
      analysis.specialty.toLowerCase().includes(search.toLowerCase())
    const matchesRisk = filterRisk === "all" || analysis.riskLevel === filterRisk
    return matchesSearch && matchesRisk
  })

  // Handle pagination
  const handleChangePage = (event: unknown, newPage: number) => {
    setPage(newPage)
  }

  const handleChangeRowsPerPage = (
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    setRowsPerPage(parseInt(event.target.value, 10))
    setPage(0)
  }

  // Pagination slice
  const paginatedAnalyses = filteredAnalyses.slice(
    page * rowsPerPage,
    page * rowsPerPage + rowsPerPage
  )

  // Helper functions for risk
  const getRiskLabel = (risk: string, status?: string) => {
    // Si le statut est completed, c'est analysé même si riskLevel est "none"
    if (status === 'completed') {
      switch (risk) {
        case "low":
          return "Faible"
        case "medium":
          return "Moyen"
        case "high":
          return "Élevé"
        case "none":
          return "Faible" // Analysé mais aucun risque détecté
        default:
          return "Faible"
      }
    }
    // Si pas completed, c'est non analysé
    return "Non analysé"
  }

  const getRiskColor = (risk: string, status?: string) => {
    if (status === 'completed') {
      switch (risk) {
        case "low":
          return "success"
        case "medium":
          return "warning"
        case "high":
          return "error"
        case "none":
          return "success" // Analysé mais aucun risque = succès
        default:
          return "success"
      }
    }
    return "default"
  }

  // Statistics - compter les rapports analysés (status completed)
  const analyzedCount = analyses.filter((a) => a.status === 'completed').length
  const lowRiskCount = analyses.filter((a) => a.status === 'completed' && a.riskLevel === "low").length
  const mediumRiskCount = analyses.filter((a) => a.status === 'completed' && a.riskLevel === "medium").length
  const highRiskCount = analyses.filter((a) => a.status === 'completed' && a.riskLevel === "high").length
  const totalAnalyses = analyses.length

  // Only count completed analyses for average originality
  const completedAnalyses = analyses.filter((a) => a.status === 'completed' && a.analyzedAt)
  const averageOriginality =
    completedAnalyses.length > 0
      ? Math.round(
        completedAnalyses.reduce((sum, a) => sum + a.originalityScore, 0) / completedAnalyses.length
      )
      : 0

  // Get the latest analysis date from completed analyses
  const latestAnalysisDate = (() => {
    if (completedAnalyses.length === 0) return "N/A"

    // Sort by analyzedAt descending and get the first one
    const sorted = [...completedAnalyses].sort((a, b) => {
      if (!a.analyzedAt) return 1
      if (!b.analyzedAt) return -1
      return new Date(b.analyzedAt).getTime() - new Date(a.analyzedAt).getTime()
    })

    return sorted[0]?.analyzedAt
      ? new Date(sorted[0].analyzedAt).toLocaleDateString("fr-FR")
      : "N/A"
  })()

  return (
    <Box sx={{ p: 3 }}>
        {/* Header */}
        <Box sx={{ mb: 4, pb: 2, borderBottom: 1, borderColor: "divider" }}>
          <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", mb: 2 }}>
            <Box>
              <Typography variant="h4" fontWeight="bold" gutterBottom>
                Dashboard Plagiat - Vue Jury
              </Typography>
              <Typography variant="body1" color="text.secondary">
                Résultats d'analyse pour tous les rapports de soutenance
              </Typography>
            </Box>
            <Box sx={{ display: 'flex', gap: 2 }}>
              <Button
                variant="contained"
                color="primary"
                startIcon={isAnalyzing ? <CircularProgress size={20} color="inherit" /> : <PlayCircle style={{ width: 20, height: 20 }} />}
                onClick={handleAutoAnalyze}
                disabled={isAnalyzing || analyses.length === 0}
                sx={{ minWidth: 200 }}
              >
                {isAnalyzing ? `Analyse en cours... (${analyzingProgress?.current || 0}/${analyzingProgress?.total || 0})` : "Analyser tout"}
              </Button>
              <Button
                variant="outlined"
                color="secondary"
                startIcon={<RefreshCw style={{ width: 20, height: 20 }} />}
                onClick={handleReanalyzeAll}
                disabled={isAnalyzing || analyses.length === 0}
                sx={{ minWidth: 150 }}
              >
                Relancer tout
              </Button>
            </Box>
          </Box>
        </Box>

        {/* Success Snackbar */}
        <Snackbar
          open={showSuccess}
          autoHideDuration={6000}
          onClose={() => setShowSuccess(false)}
          anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
        >
          <Alert onClose={() => setShowSuccess(false)} severity="success" sx={{ width: '100%' }}>
            Analyse lancée avec succès! Les résultats seront mis à jour dans quelques instants.
          </Alert>
        </Snackbar>

        {/* Error Snackbar */}
        <Snackbar
          open={!!analyzeError}
          autoHideDuration={6000}
          onClose={() => setAnalyzeError(null)}
          anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
        >
          <Alert onClose={() => setAnalyzeError(null)} severity="error" sx={{ width: '100%' }}>
            {analyzeError}
          </Alert>
        </Snackbar>

        {/* Search & Filter */}
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Grid container spacing={2} alignItems="center">
              <Grid size={{ xs: 12, md: 8 }}>
                <TextField
                  fullWidth
                  placeholder="Rechercher étudiant, matricule ou spécialité..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <Search style={{ width: 20, height: 20 }} />
                      </InputAdornment>
                    ),
                  }}
                  size="small"
                />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <FormControl fullWidth size="small">
                  <InputLabel>Filtrer par risque</InputLabel>
                  <Select
                    value={filterRisk}
                    label="Filtrer par risque"
                    onChange={(e) => setFilterRisk(e.target.value)}
                  >
                    <MenuItem value="all">Tous les risques</MenuItem>
                    <MenuItem value="low">Faible</MenuItem>
                    <MenuItem value="medium">Moyen</MenuItem>
                    <MenuItem value="high">Élevé</MenuItem>
                  </Select>
                </FormControl>
              </Grid>
            </Grid>
          </CardContent>
        </Card>

        {/* Tableau détaillé */}
        <Card sx={{ mb: 3 }}>
          <CardHeader
            title={
              <Typography variant="h6" fontWeight="bold">
                Tableau détaillé
              </Typography>
            }
          />
          <CardContent>
            <TableContainer component={Paper} variant="outlined">
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell sx={{ fontWeight: "bold" }}>Étudiant</TableCell>
                    <TableCell sx={{ fontWeight: "bold" }}>Matricule</TableCell>
                    <TableCell sx={{ fontWeight: "bold" }}>Spécialité</TableCell>
                    <TableCell sx={{ fontWeight: "bold" }}>Niveau</TableCell>
                    <TableCell align="center" sx={{ fontWeight: "bold" }}>
                      Score plagiat
                    </TableCell>
                    <TableCell align="center" sx={{ fontWeight: "bold" }}>
                      Originalité
                    </TableCell>
                    <TableCell align="center" sx={{ fontWeight: "bold" }}>
                      Risque
                    </TableCell>
                    <TableCell align="center" sx={{ fontWeight: "bold" }}>
                      Actions
                    </TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {paginatedAnalyses.map((analysis) => (
                    <TableRow key={analysis.rapportId} hover>
                      <TableCell>
                        <Box>
                          <Typography variant="body1" fontWeight="medium">
                            {analysis.studentName}
                          </Typography>
                          <Typography variant="caption" color="text.secondary">
                            {analysis.rapportName}
                          </Typography>
                        </Box>
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={analysis.studentMatricule}
                          variant="outlined"
                          size="small"
                        />
                      </TableCell>
                      <TableCell>{analysis.specialty}</TableCell>
                      <TableCell>{analysis.level}</TableCell>
                      <TableCell align="center">
                        <Typography
                          variant="h6"
                          fontWeight="bold"
                          sx={{
                            color:
                              analysis.similarityScore <= 20
                                ? theme.palette.success.main
                                : analysis.similarityScore <= 40
                                  ? theme.palette.warning.main
                                  : theme.palette.error.main,
                          }}
                        >
                          {analysis.similarityScore}%
                        </Typography>
                      </TableCell>
                      <TableCell align="center">
                        <Typography
                          variant="h6"
                          fontWeight="bold"
                          color="primary"
                        >
                          {analysis.originalityScore}%
                        </Typography>
                      </TableCell>
                      <TableCell align="center">
                        <Chip
                          label={getRiskLabel(analysis.riskLevel, analysis.status)}
                          color={getRiskColor(analysis.riskLevel, analysis.status) as any}
                          variant="outlined"
                          size="small"
                          icon={
                            analysis.riskLevel === "low" ? (
                              <CheckCircle2 style={{ width: 14, height: 14 }} />
                            ) : (
                              <AlertTriangle style={{ width: 14, height: 14 }} />
                            )
                          }
                        />
                      </TableCell>
                      <TableCell align="center">
                        <Box sx={{ display: 'flex', gap: 1, justifyContent: 'center' }}>
                          <IconButton
                            size="small"
                            onClick={() => {
                              if (analysis.id) {
                                navigate(`/jury/plagiat/analysis/${analysis.id}`)
                              } else {
                                handleReanalyze(analysis.rapportId)
                              }
                            }}
                            disabled={!analysis.id && analyzingId === analysis.rapportId}
                            title={analysis.id ? "Voir les détails" : "Lancer l'analyse"}
                          >
                            {analyzingId === analysis.rapportId ? (
                              <CircularProgress size={18} />
                            ) : (
                              <Eye style={{ width: 18, height: 18 }} />
                            )}
                          </IconButton>
                          <IconButton
                            size="small"
                            onClick={() => handleReanalyze(analysis.rapportId)}
                            disabled={analyzingId === analysis.rapportId}
                            title="Relancer l'analyse"
                            color="primary"
                          >
                            {analyzingId === analysis.rapportId ? (
                              <CircularProgress size={18} />
                            ) : (
                              <PlayCircle style={{ width: 18, height: 18 }} />
                            )}
                          </IconButton>
                        </Box>
                        {rowErrors[analysis.rapportId] && (
                          <Typography variant="caption" color="error" sx={{ display: 'block', mt: 0.5 }}>
                            {rowErrors[analysis.rapportId]}
                          </Typography>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>

            {/* Pagination */}
            <Box sx={{ display: "flex", justifyContent: "flex-end", mt: 2 }}>
              <TablePagination
                component="div"
                count={filteredAnalyses.length}
                page={page}
                onPageChange={handleChangePage}
                rowsPerPage={rowsPerPage}
                onRowsPerPageChange={handleChangeRowsPerPage}
                rowsPerPageOptions={[5, 10, 25]}
                labelRowsPerPage="Lignes par page:"
              />
            </Box>
          </CardContent>
        </Card>

        {/* Distribution des risques et Informations */}
        <Grid container spacing={3}>
          <Grid size={{ xs: 12, md: 6 }}>
            <Card>
              <CardHeader
                title={
                  <Typography variant="h6" fontWeight="bold">
                    Distribution des risques
                  </Typography>
                }
              />
              <CardContent>
                <Stack spacing={2}>
                  {/* Faible risque */}
                  <Box>
                    <Box sx={{ display: "flex", justifyContent: "space-between", mb: 0.5 }}>
                      <Typography variant="body2">Faible</Typography>
                      <Typography variant="body2" fontWeight="medium">
                        {lowRiskCount} (
                        {Math.round((lowRiskCount / totalAnalyses) * 100)}%)
                      </Typography>
                    </Box>
                    <Box sx={{ height: 8, bgcolor: "grey.200", borderRadius: 1 }}>
                      <Box
                        sx={{
                          height: "100%",
                          width: `${(lowRiskCount / totalAnalyses) * 100}%`,
                          bgcolor: theme.palette.success.main,
                          borderRadius: 1,
                        }}
                      />
                    </Box>
                  </Box>

                  {/* Moyen risque */}
                  <Box>
                    <Box sx={{ display: "flex", justifyContent: "space-between", mb: 0.5 }}>
                      <Typography variant="body2">Moyen</Typography>
                      <Typography variant="body2" fontWeight="medium">
                        {mediumRiskCount} (
                        {Math.round((mediumRiskCount / totalAnalyses) * 100)}%)
                      </Typography>
                    </Box>
                    <Box sx={{ height: 8, bgcolor: "grey.200", borderRadius: 1 }}>
                      <Box
                        sx={{
                          height: "100%",
                          width: `${(mediumRiskCount / totalAnalyses) * 100}%`,
                          bgcolor: theme.palette.warning.main,
                          borderRadius: 1,
                        }}
                      />
                    </Box>
                  </Box>

                  {/* Élevé risque */}
                  <Box>
                    <Box sx={{ display: "flex", justifyContent: "space-between", mb: 0.5 }}>
                      <Typography variant="body2">Élevé</Typography>
                      <Typography variant="body2" fontWeight="medium">
                        {highRiskCount} (
                        {Math.round((highRiskCount / totalAnalyses) * 100)}%)
                      </Typography>
                    </Box>
                    <Box sx={{ height: 8, bgcolor: "grey.200", borderRadius: 1 }}>
                      <Box
                        sx={{
                          height: "100%",
                          width: `${(highRiskCount / totalAnalyses) * 100}%`,
                          bgcolor: theme.palette.error.main,
                          borderRadius: 1,
                        }}
                      />
                    </Box>
                  </Box>
                </Stack>
              </CardContent>
            </Card>
          </Grid>

          <Grid size={{ xs: 12, md: 6 }}>
            <Card>
              <CardHeader
                title={
                  <Typography variant="h6" fontWeight="bold">
                    Informations du module
                  </Typography>
                }
              />
              <CardContent>
                <Stack spacing={2}>
                  <Box>
                    <Typography variant="body2" color="text.secondary">
                      Total rapports
                    </Typography>
                    <Typography variant="h6" fontWeight="bold">
                      {totalAnalyses} rapports
                    </Typography>
                  </Box>

                  <Divider />

                  <Box>
                    <Typography variant="body2" color="text.secondary">
                      Rapports analysés
                    </Typography>
                    <Typography variant="h6" fontWeight="bold">
                      {analyzedCount} / {totalAnalyses}
                    </Typography>
                  </Box>

                  <Divider />

                  <Box>
                    <Typography variant="body2" color="text.secondary">
                      Originalité moyenne
                    </Typography>
                    <Typography variant="h6" fontWeight="bold">
                      {averageOriginality}%
                    </Typography>
                  </Box>

                  <Divider />

                  <Box>
                    <Typography variant="body2" color="text.secondary">
                      Dernière analyse
                    </Typography>
                    <Typography variant="h6" fontWeight="bold">
                      {latestAnalysisDate}
                    </Typography>
                  </Box>
                </Stack>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      </Box>
  )
}
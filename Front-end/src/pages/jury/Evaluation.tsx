import { useState, useEffect, useRef } from 'react';
import type { PointerEvent as ReactPointerEvent } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import Box from '@mui/material/Box';
import Card from '@mui/material/Card';
import Container from '@mui/material/Container';
import useMediaQuery from '@mui/material/useMediaQuery';
import { useTheme } from '@mui/material';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import TextField from '@mui/material/TextField';
import Divider from '@mui/material/Divider';
import Slider from '@mui/material/Slider';
import Chip from '@mui/material/Chip';
import LinearProgress from '@mui/material/LinearProgress';
import SaveIcon from '@mui/icons-material/Save';
import AssignmentIcon from '@mui/icons-material/Assignment';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import OpenInFullIcon from '@mui/icons-material/OpenInFull';
import CloseFullscreenIcon from '@mui/icons-material/CloseFullscreen';

import Alert from '@mui/material/Alert';
import Collapse from '@mui/material/Collapse';
import Snackbar from '@mui/material/Snackbar';
import CircularProgress from '@mui/material/CircularProgress';

import PdfViewer from 'src/components/PdfViewer';
import { AuditResult } from 'src/sections/audit/audit-result';
import type { AnalysisResult } from 'src/api/audit-service';
import { PageHeader } from '../../components/PageHeader';
import { pageStyles } from '../../theme/pageStyles';



export default function EvaluationPage() {
    const { rapportId } = useParams();
    const navigate = useNavigate();

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [data, setData] = useState<any>(null);
    const [error, setError] = useState('');
    const [success, setSuccess] = useState('');

    // Audit IA — tâche asynchrone non bloquante
    const [auditTaskId, setAuditTaskId] = useState<string | null>(null);
    const [auditStatus, setAuditStatus] = useState<'idle' | 'processing' | 'completed' | 'error' | 'cancelled'>('idle');
    const [auditResult, setAuditResult] = useState<AnalysisResult | null>(null);
    const [auditStep, setAuditStep] = useState(0);
    const [auditPanelOpen, setAuditPanelOpen] = useState(false);
    const [auditToast, setAuditToast] = useState(false);
    const [auditErrorMsg, setAuditErrorMsg] = useState('');
    const auditStartRef = useRef<number>(0);
    const auditLaunchedRef = useRef<boolean>(false);

    // ---------- Splitter redimensionnable PDF / Évaluation ----------
    const theme = useTheme();
    const isMobile = useMediaQuery(theme.breakpoints.down('md'));
    const splitStorageKey = 'jury_eval_split_pct';
    const [splitPct, setSplitPct] = useState<number>(() => {
        const saved = localStorage.getItem(splitStorageKey);
        const v = saved ? parseFloat(saved) : NaN;
        return Number.isFinite(v) ? Math.min(70, Math.max(30, v)) : 50;
    });
    const splitPctRef = useRef(splitPct);
    splitPctRef.current = splitPct;
    const [isDragging, setIsDragging] = useState(false);
    const [evalFullscreen, setEvalFullscreen] = useState(false);
    const splitContainerRef = useRef<HTMLDivElement>(null);

    const handleSplitterPointerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
        e.preventDefault();
        const container = splitContainerRef.current;
        if (!container) return;
        const rect = container.getBoundingClientRect();
        setIsDragging(true);
        document.body.style.userSelect = 'none';
        document.body.style.cursor = 'col-resize';

        const onMove = (ev: PointerEvent) => {
            const pct = ((ev.clientX - rect.left) / rect.width) * 100;
            const minPct = Math.min(70, Math.max(1, (300 / rect.width) * 100));
            const clamped = Math.min(70, Math.max(minPct, pct));
            setSplitPct(clamped);
            splitPctRef.current = clamped;
        };
        const onUp = () => {
            setIsDragging(false);
            document.body.style.userSelect = '';
            document.body.style.cursor = '';
            window.removeEventListener('pointermove', onMove);
            window.removeEventListener('pointerup', onUp);
            localStorage.setItem(splitStorageKey, String(splitPctRef.current));
        };
        window.addEventListener('pointermove', onMove);
        window.addEventListener('pointerup', onUp);
    };

    const resetSplit = () => {
        setSplitPct(50);
        splitPctRef.current = 50;
        localStorage.removeItem(splitStorageKey);
    };

    const auditSteps = [
        'Lecture du rapport…',
        'Analyse du contenu…',
        'Vérification des critères…',
        'Génération du résumé…',
    ];
    const auditStorageKey = `audit_task_${rapportId}`;

    const authHeaders = () => ({ headers: { Authorization: `Bearer ${localStorage.getItem('token')}` } });



    useEffect(() => {
        const fetchData = async () => {
            try {
                const token = localStorage.getItem('token');
                const response = await axios.get(`http://localhost:5000/api/jury/evaluation/${rapportId}`, {
                    headers: { Authorization: `Bearer ${token}` }
                });
                setData(response.data);
            } catch (err) {
                console.error("Error loading evaluation:", err);
                setError("Impossible de charger l'évaluation.");
            } finally {
                setLoading(false);
            }
        };
        fetchData();



    }, [rapportId]);

    const handleGradeChange = (criterionId: number, value: number) => {
        if (!data) return;
        const newCriteria = data.criteria.map((c: any) => {
            if (c.id === criterionId) return { ...c, score: value };
            return c;
        });
        setData({ ...data, criteria: newCriteria });
    };

    const handleCommentChange = (criterionId: number, value: string) => {
        if (!data) return;
        const newCriteria = data.criteria.map((c: any) => {
            if (c.id === criterionId) return { ...c, comment: value };
            return c;
        });
        setData({ ...data, criteria: newCriteria });
    };

    const calculateTotal = () => {
        if (!data) return 0;
        return data.criteria.reduce((acc: number, c: any) => acc + (c.score || 0), 0);
    };

    const handleGlobalCommentChange = (value: string) => {
        setData({ ...data, global_comment: value });
    };

    const handleSave = async (submit = false) => {
        setSaving(true);
        setSuccess('');
        setError('');

        try {
            const token = localStorage.getItem('token');
            const payload = {
                evaluation_id: data.id,
                global_comment: data.global_comment,
                grades: data.criteria.map((c: any) => ({
                    criterion_id: c.id,
                    score: c.score,
                    comment: c.comment
                })),
                submit
            };

            await axios.post('http://localhost:5000/api/jury/evaluation', payload, {
                headers: { Authorization: `Bearer ${token}` }
            });

            if (submit) {
                setSuccess('Évaluation validée avec succès !');
                setTimeout(() => navigate('/jury/assigned-reports'), 2000);
            } else {
                setSuccess('Sauvegardé (brouillon).');
            }
        } catch (err) {
            console.error("Error saving:", err);
            setError("Erreur lors de la sauvegarde.");
        } finally {
            setSaving(false);
        }
    };

    // Rotation des libellés d'étape pendant l'analyse
    useEffect(() => {
        if (auditStatus !== 'processing') return;
        const t = setInterval(() => setAuditStep((s) => (s + 1) % auditSteps.length), 5000);
        return () => clearInterval(t);
    }, [auditStatus]);

    // Lancement de l'audit en arrière-plan
    const launchAudit = async () => {
        if (!data?.rapport_id || auditStatus === 'processing') return;
        try {
            const response = await axios.post(
                `http://localhost:5000/api/jury/evaluation/${data.rapport_id}/audit-async`,
                {},
                authHeaders()
            );
            const taskId = response.data.task_id;
            setAuditTaskId(taskId);
            setAuditStatus('processing');
            setAuditResult(null);
            setAuditErrorMsg('');
            auditStartRef.current = Date.now();
            localStorage.setItem(auditStorageKey, taskId);
            auditLaunchedRef.current = true;
        } catch (e) {
            console.error(e);
            setAuditStatus('error');
            setAuditErrorMsg("Le service d'audit IA est indisponible. L'évaluation manuelle reste possible.");
        }
    };

    // Reprise d'un audit en cours au retour sur la page
    useEffect(() => {
        const saved = localStorage.getItem(auditStorageKey);
        if (saved && !auditTaskId) {
            setAuditTaskId(saved);
            setAuditStatus('processing');
            auditStartRef.current = Date.now();
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [rapportId]);

    // Polling de l'état de la tâche
    useEffect(() => {
        if (!auditTaskId || auditStatus !== 'processing') return;

        const poll = async () => {
            try {
                const res = await axios.get(`http://localhost:5000/api/ai/tasks/${auditTaskId}`, authHeaders());
                const task = res.data.task;

                if (task.status === 'completed') {
                    setAuditResult(task.result);
                    setAuditStatus('completed');
                    if (auditLaunchedRef.current) setAuditToast(true);
                    auditLaunchedRef.current = false;
                    setAuditStep(0);
                } else if (task.status === 'error') {
                    setAuditStatus('error');
                    setAuditErrorMsg("L'audit IA n'a pas pu être terminé. Réessayer");
                    localStorage.removeItem(auditStorageKey);
                } else if (task.status === 'cancelled') {
                    setAuditStatus('idle');
                    localStorage.removeItem(auditStorageKey);
                } else {
                    // pending / processing — surveiller le délai max (2 min)
                    if (Date.now() - auditStartRef.current > 120000) {
                        await axios.post(`http://localhost:5000/api/ai/tasks/${auditTaskId}/cancel`, {}, authHeaders()).catch(() => {});
                        setAuditStatus('error');
                        setAuditErrorMsg("L'audit IA a dépassé le délai maximal. Réessayer");
                        localStorage.removeItem(auditStorageKey);
                    }
                }
            } catch (e) {
                console.error('Poll audit error:', e);
            }
        };

        poll();
        const interval = setInterval(poll, 3000);
        return () => clearInterval(interval);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [auditTaskId, auditStatus]);

    const handleCancelAudit = async () => {
        if (auditTaskId) {
            try {
                await axios.post(`http://localhost:5000/api/ai/tasks/${auditTaskId}/cancel`, {}, authHeaders());
            } catch (e) {
                console.error(e);
            }
        }
        setAuditStatus('idle');
        setAuditTaskId(null);
        localStorage.removeItem(auditStorageKey);
    };

    const handleAuditButton = () => {
        if (auditResult) {
            setAuditPanelOpen((o) => !o);
        } else if (auditStatus === 'completed') {
            setAuditPanelOpen(true);
        } else {
            launchAudit();
        }
    };

    const handleRelaunchAudit = () => {
        localStorage.removeItem(auditStorageKey);
        setAuditTaskId(null);
        setAuditStatus('idle');
        setAuditResult(null);
        setAuditPanelOpen(false);
        launchAudit();
    };



    if (loading) return <LinearProgress />;
    if (!data) return <Container><Alert severity="error">{error}</Alert></Container>;

    const totalScore = calculateTotal();

    return (
        <Box sx={{ p: 2 }}>
            <PageHeader
                icon={<AssignmentIcon />}
                title="Évaluation du Rapport"
                subtitle="Évaluez le rapport selon les critères définis"
            />
            <Box
                ref={splitContainerRef}
                sx={{
                    display: 'flex',
                    flexDirection: isMobile ? 'column' : 'row',
                    height: 'calc(100vh - 200px)',
                    overflow: 'hidden',
                    userSelect: isDragging ? 'none' : 'auto',
                }}
            >
            {/* Left: PDF Viewer */}
            <Box sx={{
                width: isMobile ? '100%' : `${splitPct}%`,
                height: isMobile ? '42%' : '100%',
                minWidth: isMobile ? 0 : 300,
                maxWidth: isMobile ? '100%' : '70%',
                flexShrink: 0,
                borderRight: isMobile ? 'none' : '1px solid #ddd',
                borderBottom: isMobile ? '1px solid #ddd' : 'none',
                pointerEvents: isDragging ? 'none' : 'auto',
            }}>
                <Box sx={{ p: 1, height: '100%', display: 'flex', flexDirection: 'column' }}>
                    <Box sx={{ mb: 1, display: 'flex', justifyContent: 'space-between', gap: 1 }}>
                        <Button startIcon={<ArrowBackIcon />} onClick={() => navigate('/jury/assigned-reports')}>
                            Retour
                        </Button>
                        <Box>
                            {auditStatus === 'processing' ? (
                                <Button variant="contained" color="warning" disabled startIcon={<CircularProgress size={18} />}>
                                    Analyse en cours…
                                </Button>
                            ) : auditStatus === 'error' ? (
                                <Button variant="outlined" color="error" onClick={launchAudit}>
                                    Réessayer l'audit IA
                                </Button>
                            ) : auditResult ? (
                                <Button variant="contained" color="primary" onClick={handleAuditButton}>
                                    {auditPanelOpen ? "Masquer l'audit IA" : "Voir l'audit IA"}
                                </Button>
                            ) : (
                                <Button variant="outlined" color="primary" onClick={launchAudit}>
                                    Lancer l'Audit IA
                                </Button>
                            )}
                        </Box>
                    </Box>

                    {/* Indicateur de progression non bloquant */}
                    <Collapse in={auditStatus === 'processing'}>
                        <Box
                            sx={{ mb: 1, p: 1.5, border: '1px solid #FFE0B2', borderRadius: 1, bgcolor: '#FFF8E1' }}
                            role="status"
                            aria-live="polite"
                        >
                            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 0.5 }}>
                                <CircularProgress size={16} />
                                <Typography variant="body2" fontWeight={600}>
                                    Audit IA en cours — {auditSteps[auditStep]}
                                </Typography>
                            </Box>
                            <LinearProgress sx={{ mb: 1 }} />
                            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>
                                Vous pouvez continuer à noter et sauvegarder pendant l'analyse.
                            </Typography>
                            <Button size="small" color="error" onClick={handleCancelAudit}>
                                Annuler l'analyse
                            </Button>
                        </Box>
                    </Collapse>

                    {auditStatus === 'error' && (
                        <Alert severity="error" sx={{ mb: 1 }}>
                            {auditErrorMsg || "L'audit IA n'a pas pu être terminé. Réessayer"}
                        </Alert>
                    )}

                    <Box sx={{ flexGrow: 1, overflow: 'hidden' }}>
                        <PdfViewer rapportId={rapportId || ''} />
                    </Box>
                </Box>
            </Box>

            {/* Splitter vertical redimensionnable (desktop uniquement) */}
            {!isMobile && (
                <Box
                    onPointerDown={handleSplitterPointerDown}
                    onDoubleClick={resetSplit}
                    title="Glisser pour redimensionner — double-clic pour réinitialiser"
                    sx={{
                        width: 9,
                        flexShrink: 0,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        cursor: 'col-resize',
                        touchAction: 'none',
                        userSelect: 'none',
                        bgcolor: isDragging ? '#E3F2FD' : 'transparent',
                        '&:hover': { bgcolor: '#E3F2FD' },
                    }}
                >
                    <Box sx={{
                        width: 4,
                        height: 40,
                        borderRadius: 2,
                        bgcolor: isDragging ? '#1976d2' : '#BDBDBD',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: '1px',
                    }}
                    >
                        <Typography component="span" sx={{ fontSize: 8, lineHeight: 1, color: isDragging ? '#fff' : '#616161' }}>‹</Typography>
                        <Typography component="span" sx={{ fontSize: 8, lineHeight: 1, color: isDragging ? '#fff' : '#616161' }}>›</Typography>
                    </Box>
                </Box>
            )}



            {/* Right: Evaluation Form */}
            <Box sx={evalFullscreen ? {
                position: 'fixed',
                inset: 0,
                zIndex: theme.zIndex.modal,
                height: '100%',
                width: '100%',
                overflowY: 'auto',
                p: 3,
                bgcolor: 'background.paper',
            } : isMobile ? {
                flex: 1,
                width: '100%',
                minHeight: 0,
                overflowY: 'auto',
                p: 3,
                bgcolor: 'background.paper',
            } : {
                flex: '1 1 0%',
                height: '100%',
                minWidth: 300,
                maxWidth: '70%',
                overflowY: 'auto',
                p: 3,
                bgcolor: 'background.paper',
                pointerEvents: isDragging ? 'none' : 'auto',
            }}>
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1, flexWrap: 'wrap', gap: 1 }}>
                    <Typography variant="h5" gutterBottom sx={{ mb: 0 }}>
                        Évaluation
                    </Typography>
                    <Button
                        size="small"
                        variant="outlined"
                        startIcon={evalFullscreen ? <CloseFullscreenIcon /> : <OpenInFullIcon />}
                        onClick={() => setEvalFullscreen((f) => !f)}
                    >
                        {evalFullscreen ? 'Réduire' : 'Agrandir'}
                    </Button>
                </Box>

                {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
                {success && <Alert severity="success" sx={{ mb: 2 }}>{success}</Alert>}

                {/* Panneau latéral des résultats d'audit (volet repliable) */}
                <Collapse in={auditPanelOpen && !!auditResult}>
                    <Card sx={{ mb: 3, border: '1px solid #FFE0B2' }}>
                        <Box sx={{ p: 2, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <Typography variant="h6">Audit & Analyse IA (Beta)</Typography>
                            <Box>
                                <Button size="small" onClick={handleRelaunchAudit} sx={{ mr: 1 }}>
                                    Relancer l'audit
                                </Button>
                                <Button size="small" onClick={() => setAuditPanelOpen(false)}>
                                    Fermer
                                </Button>
                            </Box>
                        </Box>
                        <Divider />
                        <Box sx={{ p: 2 }}>
                            {auditResult && <AuditResult result={auditResult} />}
                        </Box>
                    </Card>
                </Collapse>

                <Box sx={{ mb: 4 }}>
                    {data.criteria.map((c: any) => (
                        <Card key={c.id} sx={{ p: 2, mb: 2, border: '1px solid #eee' }}>
                            <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                                <Typography variant="subtitle1" fontWeight="bold">{c.name}</Typography>
                                <Typography variant="subtitle2" color="primary">
                                    {c.score}/{c.max}
                                </Typography>
                            </Box>
                            <Typography variant="caption" color="text.secondary" paragraph>
                                {c.description}
                            </Typography>

                            <Slider
                                value={c.score}
                                min={0}
                                max={c.max}
                                step={0.5}
                                valueLabelDisplay="auto"
                                onChange={(_, val) => handleGradeChange(c.id, val as number)}
                            />

                            <TextField
                                fullWidth
                                size="small"
                                placeholder="Commentaire pour ce critère..."
                                value={c.comment || ''}
                                onChange={(e) => handleCommentChange(c.id, e.target.value)}
                                sx={{ mt: 1 }}
                            />
                        </Card>
                    ))}
                </Box>

                <Divider sx={{ my: 3 }} />

                <Box sx={{ mb: 3 }}>
                    <Typography variant="h6" gutterBottom>Commentaire Global</Typography>
                    <TextField
                        fullWidth
                        multiline
                        rows={4}
                        placeholder="Appréciation générale..."
                        value={data.global_comment || ''}
                        onChange={(e) => handleGlobalCommentChange(e.target.value)}
                    />
                </Box>

                <Box sx={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    mt: 4,
                    p: 2,
                    bgcolor: 'grey.100',
                    borderRadius: 1,
                    flexWrap: 'wrap',
                    gap: 2,
                }}>
                    <Typography variant="h4" sx={{ flexShrink: 0 }}>
                        Note Totale: {totalScore}/20
                    </Typography>

                    <Box sx={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 1.5,
                        flexWrap: 'wrap',
                        justifyContent: 'flex-end',
                    }}>
                        {data.statut === 'completed' && (
                            <Chip label="Évaluation validée" color="success" size="small" />
                        )}
                        <Button
                            variant="outlined"
                            startIcon={<SaveIcon />}
                            onClick={() => handleSave(false)}
                            disabled={saving}
                            sx={{ minWidth: 'auto', whiteSpace: 'nowrap' }}
                        >
                            Sauvegarder
                        </Button>
                        <Button
                            variant="contained"
                            color="primary"
                            startIcon={<CheckCircleIcon />}
                            onClick={() => handleSave(true)}
                            disabled={saving}
                            sx={{ minWidth: 'auto', whiteSpace: 'nowrap' }}
                        >
                            {data.statut === 'completed' ? 'Re-valider' : 'Valider'}
                        </Button>
                    </Box>
                </Box>
            </Box>
            </Box>

            {/* Toast de fin d'audit */}
            <Snackbar
                open={auditToast}
                autoHideDuration={8000}
                onClose={() => setAuditToast(false)}
                anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
            >
                <Alert
                    severity="success"
                    variant="filled"
                    onClose={() => setAuditToast(false)}
                    action={
                        <Button
                            color="inherit"
                            size="small"
                            onClick={() => { setAuditToast(false); setAuditPanelOpen(true); }}
                        >
                            Voir les résultats
                        </Button>
                    }
                >
                    Audit IA terminé.
                </Alert>
            </Snackbar>
        </Box>
    );
}

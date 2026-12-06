import { useState, useEffect } from 'react';
import axios from 'axios';
import { useNavigate } from 'react-router-dom';
import Box from '@mui/material/Box';
import Card from '@mui/material/Card';
import Container from '@mui/material/Container';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import TableCell from '@mui/material/TableCell';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import LinearProgress from '@mui/material/LinearProgress';
import Alert from '@mui/material/Alert';
import EditIcon from '@mui/icons-material/Edit';
import EditNoteIcon from '@mui/icons-material/EditNote';
import IconButton from '@mui/material/IconButton';
import Tooltip from '@mui/material/Tooltip';
import HowToRegIcon from '@mui/icons-material/HowToReg';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import CancelIcon from '@mui/icons-material/Cancel';
import AssignmentIcon from '@mui/icons-material/Assignment';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import { PageHeader } from '../../components/PageHeader';
import { PresenceDialog } from '../../components/jury';
import { pageStyles } from '../../theme/pageStyles';
import { getFiliereLabel } from '../../constants/filieres';
import { authFetch } from '../../utils/authFetch';

export default function MyReports() {
    const navigate = useNavigate();
    const [loading, setLoading] = useState(true);
    const [reports, setReports] = useState<any[]>([]);
    const [completeDialog, setCompleteDialog] = useState<{ open: boolean; soutenanceId: number | null; studentName?: string; soutenanceInfo?: string }>({ open: false, soutenanceId: null });
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState('');

    const fetchReports = async () => {
        try {
            const token = localStorage.getItem('token');
            const response = await axios.get('http://localhost:5000/api/jury/reports', {
                headers: { Authorization: `Bearer ${token}` }
            });
            setReports(response.data);
        } catch (error) {
            console.error("Error fetching reports:", error);
            setError("Erreur lors du chargement des soutenances");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchReports();
    }, []);

    const openCompleteDialog = (row: any) => {
        const info = row.soutenance_date
            ? `${new Date(row.soutenance_date).toLocaleDateString('fr-FR')}${row.soutenance_time ? ' à ' + row.soutenance_time : ''}`
            : undefined;
        setCompleteDialog({ open: true, soutenanceId: row.soutenance_id, studentName: row.student, soutenanceInfo: info });
    };

    const handleComplete = async (present: boolean) => {
        if (!completeDialog.soutenanceId) return;
        try {
            setSaving(true);
            const token = localStorage.getItem('token');
            await axios.post(
                `http://localhost:5000/api/soutenances/${completeDialog.soutenanceId}/complete`,
                { student_present: present },
                { headers: { Authorization: `Bearer ${token}` } }
            );
            setCompleteDialog({ open: false, soutenanceId: null });
            fetchReports();
        } catch (e) {
            console.error(e);
            setError("Erreur lors du marquage de la soutenance");
        } finally {
            setSaving(false);
        }
    };

    const downloadPV = async (soutenanceId: number, studentName: string) => {
        try {
            const res = await authFetch(`http://localhost:5000/api/ai/pv-pdf/${soutenanceId}`);
            if (!res.ok) {
                alert('Erreur lors de la génération du procès-verbal');
                return;
            }
            const blob = await res.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `PV_${(studentName || 'soutenance').replace(/\s+/g, '_')}.pdf`;
            a.click();
            window.URL.revokeObjectURL(url);
        } catch {
            alert('Erreur de connexion');
        }
    };

    const getStatusColor = (status: string) => {
        switch (status) {
            case 'completed': return 'success';
            case 'pending': return 'warning';
            default: return 'default';
        }
    };

    if (loading) return <LinearProgress />;

    return (
        <Container maxWidth="xl">
            <PageHeader
                icon={<AssignmentIcon />}
                title="Mes soutenances"
                subtitle="Soutenance = événement a eu lieu · Présence = étudiant était là · Rapport noté = jury a évalué"
            />

            {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

            <Card sx={pageStyles.card}>
                <TableContainer sx={pageStyles.tableContainer}>
                    <Table>
                        <TableHead>
                            <TableRow>
                                <TableCell>Titre du Rapport</TableCell>
                                <TableCell>Étudiant</TableCell>
                                <TableCell>Filière</TableCell>
                                <TableCell>Date Soutenance</TableCell>
                                <TableCell>Soutenance</TableCell>
                                <TableCell sx={{ whiteSpace: 'nowrap' }}>Présence</TableCell>
                                <TableCell>Rapport noté</TableCell>
                                <TableCell>Note</TableCell>
                                <TableCell align="right" sx={{ width: 170, minWidth: 170 }}>Actions</TableCell>
                            </TableRow>
                        </TableHead>
                        <TableBody>
                            {reports.length === 0 ? (
                                <TableRow>
                                    <TableCell colSpan={8} align="center">
                                        Aucun rapport assigné.
                                    </TableCell>
                                </TableRow>
                            ) : (
                                reports.map((row) => (
                                    <TableRow key={row.id} hover>
                                        <TableCell>{row.title}</TableCell>
                                        <TableCell>{row.student}</TableCell>
                                        <TableCell>{getFiliereLabel(row.filiere)} ({row.niveau})</TableCell>
                                        <TableCell>{new Date(row.soutenance_date).toLocaleDateString()}</TableCell>
                                        <TableCell>
                                            <Chip
                                                label={row.soutenance_status === 'done' ? 'Passée' : row.soutenance_status === 'cancelled' ? 'Annulée' : row.soutenance_status === 'postponed' ? 'Reportée' : 'Pas encore passée'}
                                                color={row.soutenance_status === 'done' ? 'success' : row.soutenance_status === 'cancelled' ? 'default' : row.soutenance_status === 'postponed' ? 'warning' : 'info'}
                                                size="small"
                                            />
                                        </TableCell>
                                        <TableCell sx={{ whiteSpace: 'nowrap' }}>
                                            {row.student_present === true ? (
                                                <Chip
                                                    icon={<CheckCircleIcon />}
                                                    label="Présent"
                                                    size="small"
                                                    sx={{
                                                        bgcolor: '#E6F4EA',
                                                        color: '#1B5E20',
                                                        fontWeight: 600,
                                                        '& .MuiChip-icon': { color: '#1B5E20' },
                                                    }}
                                                />
                                            ) : row.student_present === false ? (
                                                <Chip
                                                    icon={<CancelIcon />}
                                                    label="Absent"
                                                    size="small"
                                                    sx={{
                                                        bgcolor: '#FDECEA',
                                                        color: '#8C1D18',
                                                        fontWeight: 600,
                                                        '& .MuiChip-icon': { color: '#8C1D18' },
                                                    }}
                                                />
                                            ) : (
                                                <Tooltip title="Marquer présence/absence">
                                                    <IconButton
                                                        size="small"
                                                        onClick={() => openCompleteDialog(row)}
                                                        aria-label={`Marquer la présence de ${row.student}`}
                                                        sx={{
                                                            border: '1px solid',
                                                            borderColor: 'success.main',
                                                            color: 'success.main',
                                                            borderRadius: '6px',
                                                            '&:hover': { bgcolor: 'success.50' },
                                                        }}
                                                    >
                                                        <HowToRegIcon fontSize="small" />
                                                    </IconButton>
                                                </Tooltip>
                                            )}
                                        </TableCell>
                                        <TableCell>
                                            <Chip
                                                label={row.evaluation_status === 'completed' ? 'Noté' : 'À noter'}
                                                color={getStatusColor(row.evaluation_status) as any}
                                                size="small"
                                            />
                                        </TableCell>
                                        <TableCell>
                                            {row.note !== null && row.note !== undefined ? (
                                                <Typography fontWeight="bold">{row.note}/20</Typography>
                                            ) : '-'}
                                        </TableCell>
                                        <TableCell align="right" sx={{ width: 170, minWidth: 170, whiteSpace: 'nowrap' }}>
                                            <Box sx={{ display: 'flex', gap: '8px', justifyContent: 'flex-end' }}>
                                                {row.soutenance_status === 'done' && (
                                                    <Tooltip title="Télécharger le procès-verbal PDF">
                                                        <IconButton
                                                            onClick={() => downloadPV(row.soutenance_id, row.student)}
                                                            aria-label={`Télécharger le PV de ${row.student}`}
                                                            sx={{
                                                                width: 44,
                                                                height: 44,
                                                                border: '1px solid',
                                                                borderColor: 'error.main',
                                                                color: 'error.main',
                                                                borderRadius: '8px',
                                                                '&:hover': { bgcolor: 'error.50' },
                                                            }}
                                                        >
                                                            <PictureAsPdfIcon />
                                                        </IconButton>
                                                    </Tooltip>
                                                )}
                                                {row.evaluation_status === 'completed' ? (
                                                    <Tooltip title="Modifier l'évaluation">
                                                        <IconButton
                                                            onClick={() => navigate(`/jury/evaluation/${row.id}`)}
                                                            aria-label={`Modifier l'évaluation de ${row.student}`}
                                                            sx={{
                                                                width: 44,
                                                                height: 44,
                                                                border: '1px solid',
                                                                borderColor: 'primary.main',
                                                                color: 'primary.main',
                                                                borderRadius: '8px',
                                                                '&:hover': { bgcolor: 'primary.50' },
                                                            }}
                                                        >
                                                            <EditNoteIcon />
                                                        </IconButton>
                                                    </Tooltip>
                                                ) : (
                                                    <Tooltip title="Évaluer">
                                                        <IconButton
                                                            onClick={() => navigate(`/jury/evaluation/${row.id}`)}
                                                            aria-label={`Évaluer la soutenance de ${row.student}`}
                                                            sx={{
                                                                width: 44,
                                                                height: 44,
                                                                bgcolor: 'primary.main',
                                                                color: '#fff',
                                                                borderRadius: '8px',
                                                                '&:hover': { bgcolor: 'primary.dark' },
                                                            }}
                                                        >
                                                            <EditIcon />
                                                        </IconButton>
                                                    </Tooltip>
                                                )}
                                            </Box>
                                        </TableCell>
                                    </TableRow>
                                ))
                            )}
                        </TableBody>
                    </Table>
                </TableContainer>
            </Card>

            {/* Dialogue marquage présence */}
            <PresenceDialog
                open={completeDialog.open}
                onClose={() => setCompleteDialog({ open: false, soutenanceId: null })}
                onConfirm={handleComplete}
                studentName={completeDialog.studentName}
                soutenanceInfo={completeDialog.soutenanceInfo}
                saving={saving}
            />
        </Container>
    );
}

import { useState, useEffect } from 'react';
import Dialog from '@mui/material/Dialog';
import DialogTitle from '@mui/material/DialogTitle';
import DialogContent from '@mui/material/DialogContent';
import DialogActions from '@mui/material/DialogActions';
import Button from '@mui/material/Button';
import Typography from '@mui/material/Typography';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import CancelIcon from '@mui/icons-material/Cancel';

interface PresenceDialogProps {
    open: boolean;
    onClose: () => void;
    onConfirm: (present: boolean) => void;
    studentName?: string;
    soutenanceInfo?: string;
    saving?: boolean;
}

type Choice = 'present' | 'absent' | null;

const optionSx = (selected: boolean, kind: 'present' | 'absent') => ({
    position: 'relative' as const,
    display: 'flex',
    alignItems: 'center',
    gap: '12px',
    minHeight: 48,
    px: 2,
    py: 1.5,
    width: '100%',
    borderRadius: '10px',
    border: '2px solid',
    cursor: 'pointer',
    userSelect: 'none' as const,
    transition: 'background-color .15s, border-color .15s',
    ...(kind === 'present'
        ? {
            color: selected ? '#1B5E20' : 'text.primary',
            borderColor: selected ? '#2E7D32' : '#D0D5DD',
            bgcolor: selected ? '#E6F4EA' : 'background.paper',
            '&:hover': { borderColor: '#2E7D32', bgcolor: selected ? '#E6F4EA' : '#F1F8F2' },
        }
        : {
            color: selected ? '#8C1D18' : 'text.primary',
            borderColor: selected ? '#B3261E' : '#D0D5DD',
            bgcolor: selected ? '#FDECEA' : 'background.paper',
            '&:hover': { borderColor: '#B3261E', bgcolor: selected ? '#FDECEA' : '#FDF3F2' },
        }),
    '&:focus-within': {
        outline: '2px solid #1B5E20',
        outlineOffset: '2px',
    },
});

export default function PresenceDialog({
    open,
    onClose,
    onConfirm,
    studentName,
    soutenanceInfo,
    saving = false,
}: PresenceDialogProps) {
    const [choice, setChoice] = useState<Choice>(null);

    // Réinitialiser le choix à chaque ouverture de la fenêtre
    useEffect(() => {
        if (open) setChoice(null);
    }, [open]);

    const confirmLabel =
        choice === 'present' ? 'Confirmer la présence'
        : choice === 'absent' ? "Confirmer l'absence"
        : 'Confirmer';

    const confirmBg =
        choice === 'present' ? '#2E7D32'
        : choice === 'absent' ? '#B3261E'
        : undefined;

    return (
        <Dialog open={open} onClose={onClose} maxWidth="xs" fullWidth>
            <DialogTitle>Marquer la soutenance comme effectuée</DialogTitle>
            <DialogContent>
                {(studentName || soutenanceInfo) && (
                    <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
                        {[studentName, soutenanceInfo].filter(Boolean).join(' — ')}
                    </Typography>
                )}

                <Box
                    component="fieldset"
                    sx={{ border: 0, m: 0, p: 0, mt: 1 }}
                >
                    <Box
                        component="legend"
                        sx={{ p: 0, mb: 1, fontSize: '0.95rem', fontWeight: 600 }}
                    >
                        L'étudiant était-il présent ?
                    </Box>

                    <Box sx={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                        <Box component="label" sx={optionSx(choice === 'present', 'present')}>
                            <input
                                type="radio"
                                name="student-presence"
                                value="present"
                                checked={choice === 'present'}
                                onChange={() => setChoice('present')}
                                style={{ position: 'absolute', opacity: 0, width: 1, height: 1 }}
                            />
                            <CheckCircleIcon sx={{ color: '#2E7D32', fontSize: 28 }} aria-hidden />
                            <Typography component="span" fontWeight={600}>Présent</Typography>
                        </Box>

                        <Box component="label" sx={optionSx(choice === 'absent', 'absent')}>
                            <input
                                type="radio"
                                name="student-presence"
                                value="absent"
                                checked={choice === 'absent'}
                                onChange={() => setChoice('absent')}
                                style={{ position: 'absolute', opacity: 0, width: 1, height: 1 }}
                            />
                            <CancelIcon sx={{ color: '#B3261E', fontSize: 28 }} aria-hidden />
                            <Typography component="span" fontWeight={600}>Absent</Typography>
                        </Box>
                    </Box>
                </Box>

                {choice === 'absent' && (
                    <Alert severity="warning" sx={{ mt: 2 }}>
                        L'étudiant recevra automatiquement une notification et un email lui demandant de se justifier auprès de l'administration le lendemain à 9h.
                    </Alert>
                )}
            </DialogContent>
            <DialogActions sx={{ px: 3, pb: 2 }}>
                <Button onClick={onClose} color="primary" sx={{ textTransform: 'none' }}>
                    Annuler
                </Button>
                <Button
                    variant="contained"
                    disabled={!choice || saving}
                    onClick={() => choice && onConfirm(choice === 'present')}
                    sx={{
                        textTransform: 'none',
                        minWidth: 170,
                        ...(confirmBg ? { bgcolor: confirmBg, '&:hover': { bgcolor: confirmBg, filter: 'brightness(0.92)' } } : {}),
                    }}
                >
                    {saving ? 'Enregistrement...' : confirmLabel}
                </Button>
            </DialogActions>
        </Dialog>
    );
}

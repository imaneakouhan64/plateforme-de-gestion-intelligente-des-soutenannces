import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import {
  Box,
  Card,
  Grid,
  Alert,
  Button,
  MenuItem,
  TextField,
  Typography,
  CardContent,
  CircularProgress,
} from "@mui/material";
import {
  getStudentProfile,
  updateStudentProfile,
} from "../../api/studentProfile";
import { PageHeader } from "../../components/PageHeader";
import { pageStyles } from "../../theme/pageStyles";
import { getFiliereLabel, NIVEAUX as NIVEAUX_LIST } from "../../constants/filieres";
import SaveIcon from "@mui/icons-material/Save";

export default function EditStudentProfile() {
  const [profile, setProfile] = useState<any>(null);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState(false);
  const nav = useNavigate();

  /* ================= LOAD PROFILE ================= */
  useEffect(() => {
    getStudentProfile()
      .then(setProfile)
      .catch(() => setError(true));
  }, []);

  if (error) {
    return (
      <Typography color="error">
        Impossible de charger le profil
      </Typography>
    );
  }

  if (!profile) {
    return <CircularProgress />;
  }

  /* ================= SUBMIT ================= */
  const submit = async () => {
    try {
      // ✅ on envoie UNIQUEMENT les champs autorisés
      await updateStudentProfile({
        tel: profile.tel,
        niveau: profile.niveau,
      });

      setSuccess(true);
      setTimeout(() => nav("/student/profile"), 1200);
    } catch {
      setError(true);
    }
  };

  return (
    <Box maxWidth={900} mx="auto">
      <PageHeader
        icon={<SaveIcon />}
        title="Modifier mon Profil"
        subtitle="Mettez à jour vos informations personnelles"
      />

      {success && <Alert severity="success" sx={pageStyles.alert}>Profil mis à jour</Alert>}

      <Card sx={pageStyles.card}>
        <CardContent>
          <Grid container spacing={2}>

            {/* ===== CHAMPS NON MODIFIABLES ===== */}
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label="Nom" value={profile.name} fullWidth disabled />
            </Grid>

            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label="Prénom" value={profile.prenom} fullWidth disabled />
            </Grid>

            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                label="Email académique"
                value={profile.email}
                fullWidth
                disabled
              />
            </Grid>

            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label="CIN" value={profile.cin} fullWidth disabled />
            </Grid>

            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label="CNE" value={profile.cne} fullWidth disabled />
            </Grid>

            <Grid size={{ xs: 12, md: 6 }}>
              <TextField label="Filière" value={getFiliereLabel(profile.filiere)} fullWidth disabled />
            </Grid>

            {/* ===== CHAMPS MODIFIABLES ===== */}
            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                fullWidth
                label="Téléphone"
                value={profile.tel || ""}
                onChange={(e) =>
                  setProfile({ ...profile, tel: e.target.value })
                }
              />
            </Grid>

            <Grid size={{ xs: 12, md: 6 }}>
              <TextField
                fullWidth
                select
                label="Niveau"
                value={profile.niveau}
                onChange={(e) =>
                  setProfile({ ...profile, niveau: e.target.value })
                }
              >
                {NIVEAUX_LIST.map((niv) => (
                  <MenuItem key={niv.value} value={niv.value}>
                    {niv.label}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>

          </Grid>

          <Button
            variant="contained"
            sx={{ mt: 3, ...pageStyles.button }}
            onClick={submit}
          >
            <SaveIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Enregistrer
          </Button>
        </CardContent>
      </Card>
    </Box>
  );
}

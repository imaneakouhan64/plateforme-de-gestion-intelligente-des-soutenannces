import { Box, Card, Button, Typography } from "@mui/material";
import { useNavigate } from "react-router-dom";
import GroupsIcon from "@mui/icons-material/Groups";

// ⚠️ Mets tes vraies images ici
import studentIcon from "../assets/student.png";
import staffIcon from "../assets/user.png";
import schoolLogo from "../assets/logo.png";

export default function ChooseRole() {
  const nav = useNavigate();

  return (
    <Box
      sx={{
        minHeight: "100vh",
        background: "linear-gradient(135deg, #EEF2FF, #F8FAFC)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        px: 2,
      }}
    >
      {/* ===== LOGO ECOLE ===== */}
      <Box mb={6} textAlign="center">
        <img
          src={schoolLogo}
          alt="School Logo"
          style={{ height: 80, marginBottom: 12 }}
        />
        <Typography variant="h4" fontWeight="bold">
          Plateforme de Gestion des Soutenances
        </Typography>
        <Typography color="text.secondary">
          Choisissez votre espace
        </Typography>
      </Box>

      {/* ===== CARDS ===== */}
      <Box
        sx={{
          display: "flex",
          gap: 4,
          flexWrap: "wrap",
          justifyContent: "center",
        }}
      >
        {/* ================= ETUDIANT ================= */}
        <Card
          sx={{
            width: 280,
            p: 4,
            textAlign: "center",
            borderRadius: 4,
            cursor: "pointer",
            transition: "0.3s",
            border: "2px solid #1976d2",
            "&:hover": {
              transform: "translateY(-6px)",
              boxShadow: "0 20px 40px rgba(25, 118, 210, 0.25)",
            },
          }}
          onClick={() => nav("/login", { state: { role: "student" } })}
        >
          <img
            src={studentIcon}
            alt="Étudiant"
            style={{ height: 100, marginBottom: 16 }}
          />

          <Typography variant="h6" fontWeight="bold" mb={1} color="#1976d2">
            Espace Étudiant
          </Typography>

          <Typography color="text.secondary" mb={3} fontSize="14px">
            Dépôt de rapport, suivi et soutenance
          </Typography>

          <Button
            fullWidth
            variant="contained"
            sx={{ mb: 1, bgcolor: "#1976d2" }}
            onClick={(e) => {
              e.stopPropagation();
              nav("/login", { state: { role: "student" } });
            }}
          >
            Se connecter
          </Button>

          <Button
            fullWidth
            variant="outlined"
            onClick={(e) => {
              e.stopPropagation();
              nav("/register/student");
            }}
          >
            Créer un compte
          </Button>
        </Card>

        {/* ================= JURY ================= */}
        <Card
          sx={{
            width: 280,
            p: 4,
            textAlign: "center",
            borderRadius: 4,
            cursor: "pointer",
            transition: "0.3s",
            border: "2px solid #2e7d32",
            "&:hover": {
              transform: "translateY(-6px)",
              boxShadow: "0 20px 40px rgba(46, 125, 50, 0.25)",
            },
          }}
          onClick={() => nav("/login", { state: { role: "jury" } })}
        >
          <GroupsIcon sx={{ fontSize: 100, color: "#2e7d32", mb: 2 }} />

          <Typography variant="h6" fontWeight="bold" mb={1} color="#2e7d32">
            Espace Jury
          </Typography>

          <Typography color="text.secondary" mb={3} fontSize="14px">
            Évaluation et suivi des soutenances
          </Typography>

          <Button
            fullWidth
            variant="contained"
            sx={{ mb: 1, bgcolor: "#2e7d32" }}
            onClick={(e) => {
              e.stopPropagation();
              nav("/login", { state: { role: "jury" } });
            }}
          >
            Se connecter
          </Button>

          <Typography variant="body2" color="text.secondary" sx={{ mt: 1, textAlign: "center", fontSize: 12 }}>
            Les comptes jury sont créés par l'administration
          </Typography>
        </Card>

        {/* ================= ADMIN ================= */}
        <Card
          sx={{
            width: 280,
            p: 4,
            textAlign: "center",
            borderRadius: 4,
            cursor: "pointer",
            transition: "0.3s",
            border: "2px solid #ed6c02",
            "&:hover": {
              transform: "translateY(-6px)",
              boxShadow: "0 20px 40px rgba(237, 108, 2, 0.25)",
            },
          }}
          onClick={() => nav("/login", { state: { role: "admin" } })}
        >
          <img
            src={staffIcon}
            alt="Admin"
            style={{ height: 100, marginBottom: 16 }}
          />

          <Typography variant="h6" fontWeight="bold" mb={1} color="#ed6c02">
            Espace Admin
          </Typography>

          <Typography color="text.secondary" mb={3} fontSize="14px">
            Gestion, planification et validation
          </Typography>

          <Button
            fullWidth
            variant="contained"
            sx={{ mb: 1, bgcolor: "#ed6c02" }}
            onClick={(e) => {
              e.stopPropagation();
              nav("/login", { state: { role: "admin" } });
            }}
          >
            Se connecter
          </Button>

          <Typography variant="body2" color="text.secondary" sx={{ mt: 1, textAlign: "center", fontSize: 12 }}>
            Les comptes admin sont créés par le super-admin
          </Typography>
        </Card>
      </Box>
    </Box>
  );
}

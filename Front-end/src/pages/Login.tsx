import { useState, useEffect } from "react";
import { loginUser } from "../api/auth";
import { useNavigate, useLocation } from "react-router-dom";
import { useColorMode } from "src/hooks/use-color-mode";

import {
  Box,
  Card,
  Button,
  Divider,
  TextField,
  Typography,
  InputAdornment,
} from "@mui/material";

import EmailIcon from "@mui/icons-material/Email";
import LockIcon from "@mui/icons-material/Lock";

export default function Login() {
  const nav = useNavigate();
  const location = useLocation();
  const { setColorMode } = useColorMode();

  // 🔥 Forcer le mode light sur la page de login
  useEffect(() => {
    setColorMode('light');
  }, [setColorMode]);

  // 🔥 rôle attendu depuis ChooseRole
  const expectedRole = location.state?.role; // "student" | "jury" | "admin" | undefined

  // Si aucun rôle n'est spécifié, rediriger vers ChooseRole
  useEffect(() => {
    if (!expectedRole) {
      nav("/", { replace: true });
    }
  }, [expectedRole, nav]);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Ne rien afficher si pas de rôle (redirection en cours)
  if (!expectedRole) {
    return null;
  }

  const login = async () => {
    try {
      const res = await loginUser({ email, password });

      const userRole = res.data.user.role;

      // 🔐 CONTRÔLE DE COHÉRENCE ROLE ↔ ESPACE
      if (expectedRole === "student" && userRole !== "student") {
        alert("Ce compte n'est pas un compte étudiant.");
        return;
      }

      if (expectedRole === "jury" && userRole !== "jury" && userRole !== "teacher") {
        alert("Ce compte n'est pas un compte jury/enseignant.");
        return;
      }

      if (expectedRole === "admin" && userRole !== "admin" && userRole !== "chef") {
        alert("Ce compte n'est pas un compte admin.");
        return;
      }

      if (expectedRole === "jury" && userRole === "student") {
        alert("Ce compte étudiant ne peut pas accéder à l'espace jury.");
        return;
      }

      if (expectedRole === "admin" && userRole === "student") {
        alert("Ce compte étudiant ne peut pas accéder à l'espace admin.");
        return;
      }

      // 🔥 Sauvegarde token + rôle
      localStorage.setItem("token", res.data.token);
      localStorage.setItem("role", userRole);
      localStorage.setItem("user", JSON.stringify(res.data.user));

      // 🔥 Redirection selon le rôle RÉEL
      switch (userRole) {
        case "student":
          nav("/student/dashboard");
          break;
        case "teacher":
        case "jury":
          nav("/jury/dashboard");
          break;

        case "admin":
        case "chef":
          nav("/app");
          break;
        default:
          nav("/");
      }
    } catch {
      alert("Email ou mot de passe incorrect");
    }
  };

  return (
    <Box
      sx={{
        height: "100vh",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        background: "linear-gradient(135deg, #EEF2FF, #F8FAFC)",
      }}
    >
      <Card
        sx={{
          width: 420,
          p: 4,
          borderRadius: 5,
          boxShadow: "0 10px 40px rgba(0,0,0,0.25)",
          background: "rgba(255,255,255,0.9)",
        }}
      >

        {/* LOGO */}
        <Box sx={{ textAlign: "center", mb: 2 }}>
          <img src="/assets/logo.png" alt="ENSIAS Logo" style={{ width: 180 }} />
        </Box>

        <Typography
          variant="h6"
          textAlign="center"
          fontWeight="bold"
          color="primary"
        >
          École Nationale Supérieure de l’Intelligence Artificielle
        </Typography>

        <Typography textAlign="center" mb={1} fontSize="14px">
          Université Ibn Zohr – Taroudant
        </Typography>

        <Divider sx={{ my: 2 }} />

        {/* TYPE DE CONNEXION */}
        <Box sx={{ textAlign: "center", mb: 3 }}>
          {expectedRole === "student" ? (
            <Typography variant="h6" fontWeight="bold" color="#1976d2">
              Connexion Espace Étudiant
            </Typography>
          ) : expectedRole === "jury" ? (
            <Typography variant="h6" fontWeight="bold" color="#2e7d32">
              Connexion Espace Jury
            </Typography>
          ) : expectedRole === "admin" ? (
            <Typography variant="h6" fontWeight="bold" color="#ed6c02">
              Connexion Espace Admin
            </Typography>
          ) : null}
        </Box>

        {/* EMAIL */}
        <TextField
          fullWidth
          label="Email"
          margin="normal"
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <EmailIcon color="primary" />
              </InputAdornment>
            ),
            sx: { borderRadius: 3 },
          }}
          onChange={(e) => setEmail(e.target.value)}
        />

        {/* PASSWORD */}
        <TextField
          fullWidth
          type="password"
          label="Mot de passe"
          margin="normal"
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <LockIcon color="primary" />
              </InputAdornment>
            ),
            sx: { borderRadius: 3 },
          }}
          onChange={(e) => setPassword(e.target.value)}
        />

        <Button
          fullWidth
          variant="contained"
          sx={{
            mt: 3,
            py: 1.3,
            fontWeight: "bold",
            borderRadius: 3,
          }}
          onClick={login}
        >
          Se connecter
        </Button>

        {/* LIEN CRÉATION COMPTE - SEULEMENT POUR ÉTUDIANTS */}
        {expectedRole === "student" ? (
          <Typography textAlign="center" mt={2}>
            Pas de compte ?{" "}
            <a href="/register/student" style={{ color: "#1565C0", fontWeight: 600 }}>
              Créer un compte étudiant
            </a>
          </Typography>
        ) : (
          <Typography textAlign="center" mt={2} variant="body2" color="text.secondary">
            Les comptes administration sont créés par l'administrateur
          </Typography>
        )}
      </Card>
    </Box>
  );
}

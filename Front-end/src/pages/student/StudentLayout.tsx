/* ============================
   IMPORTS (ESLint OK)
============================ */

import { useState, useEffect } from "react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";

import {
  Box,
  List,
  Menu,
  AppBar,
  Avatar,
  Drawer,
  Divider,
  Toolbar,
  MenuItem,
  IconButton,
  Typography,
  ListItemIcon,
  ListItemText,
  ListItemButton,
  Badge,
} from "@mui/material";

import DarkModeIcon from "@mui/icons-material/DarkMode";
import DashboardIcon from "@mui/icons-material/Dashboard";
import DescriptionIcon from "@mui/icons-material/Description";
import EventIcon from "@mui/icons-material/Event";
import NotificationsIcon from "@mui/icons-material/Notifications";
import PersonIcon from "@mui/icons-material/Person";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import FolderIcon from "@mui/icons-material/Folder";
import FolderOpenIcon from "@mui/icons-material/FolderOpen";
import CampaignIcon from "@mui/icons-material/Campaign";


/* ============================
   CONSTANTES
============================ */

const drawerWidth = 260;

/* ============================
   COMPONENT
============================ */

export default function StudentLayout() {
  const nav = useNavigate();
  const location = useLocation();

  const [user, setUser] = useState<any>(null);
  const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);
  const [darkMode, setDarkMode] = useState(false);

  /* ================= LOAD USER & THEME ================= */
  useEffect(() => {
    const storedUser = localStorage.getItem("user");
    if (storedUser) setUser(JSON.parse(storedUser));

    const savedDark = localStorage.getItem("darkMode");
    if (savedDark) setDarkMode(savedDark === "true");
  }, []);

  useEffect(() => {
    localStorage.setItem("darkMode", darkMode.toString());
  }, [darkMode]);

  /* ================= LOAD UNREAD ANNOUNCEMENTS ================= */
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (!token) return;

    const fetchUnread = () => {
      fetch("http://localhost:5000/api/announcements/unread-count", {
        headers: { Authorization: `Bearer ${token}` },
      })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => setUnreadCount(d?.unread_count || 0))
        .catch(() => {});
    };

    fetchUnread();
    const interval = setInterval(fetchUnread, 60000);
    const onFocus = () => fetchUnread();
    const onChanged = () => fetchUnread();
    window.addEventListener("focus", onFocus);
    window.addEventListener("announcements:changed", onChanged);
    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("announcements:changed", onChanged);
    };
  }, []);

  /* ================= ACTIONS ================= */
  const logout = () => {
    localStorage.clear();
    nav("/login");
  };

  const goProfile = () => {
    setAnchorEl(null);
    nav("/student/profile");
  };

  /* ================= MENU ================= */
  const menuItems = [
    { label: "Dashboard", icon: <DashboardIcon />, path: "/student/dashboard" },
    { label: "Annonces", icon: <CampaignIcon />, path: "/student/annonces" },
    { label: "Historique Fichiers", icon: <FolderOpenIcon />, path: "/student/historique-fichiers" },
    { label: "Soutenance", icon: <EventIcon />, path: "/student/soutenance" },
    { label: "Assistant IA", icon: <AutoAwesomeIcon />, path: "/student/assistant" },
    { label: "Dossier Soutenance", icon: <FolderIcon />, path: "/student/defense-file" },
    { label: "Profil", icon: <PersonIcon />, path: "/student/profile" },
  ];

  return (
    <Box
      sx={{
        display: "flex",
        minHeight: "100vh",
        backgroundColor: darkMode ? "#0B1220" : "#FFFFFF",
        color: darkMode ? "#E5E7EB" : "#111827",
      }}
    >
      {/* ================= SIDEBAR ================= */}
      <Drawer
        variant="permanent"
        sx={{
          width: drawerWidth,
          [`& .MuiDrawer-paper`]: {
            width: drawerWidth,
            backgroundColor: darkMode ? "#020617" : "#F5F6F8",
            borderRight: "1px solid",
            borderColor: darkMode ? "#1F2937" : "#E5E7EB",
          },
        }}
      >
        <Box sx={{ p: 3 }}>
          <Typography fontWeight="bold">Espace Étudiant</Typography>
        </Box>

        <List>
          {menuItems.map((item) => {
            const active = location.pathname === item.path;

            return (
              <ListItemButton
                key={item.label}
                onClick={() => nav(item.path)}
                sx={{
                  mx: 2,
                  mb: 1,
                  borderRadius: 2,
                  backgroundColor: active
                    ? darkMode
                      ? "#1E3A8A"
                      : "#E0ECFF"
                    : "transparent",
                }}
              >
                <ListItemIcon
                  sx={{
                    color: active
                      ? darkMode
                        ? "#BFDBFE"
                        : "#2563EB"
                      : darkMode
                      ? "#9CA3AF"
                      : "#6B7280",
                  }}
                >
                  {item.icon}
                </ListItemIcon>
                <ListItemText primary={item.label} />
              </ListItemButton>
            );
          })}
        </List>
      </Drawer>

      {/* ================= CONTENT ================= */}
      <Box sx={{ flexGrow: 1 }}>
        {/* ================= TOP BAR ================= */}
        <AppBar
          position="static"
          elevation={0}
          sx={{
            backgroundColor: darkMode ? "#0B1220" : "#FFFFFF",
            borderBottom: "1px solid",
            borderColor: darkMode ? "#1F2937" : "#E5E7EB",
            color: darkMode ? "#E5E7EB" : "#111827",
          }}
        >
          <Toolbar sx={{ justifyContent: "flex-end", gap: 2 }}>
            <IconButton onClick={() => setDarkMode(!darkMode)}>
              <DarkModeIcon />
            </IconButton>

            <IconButton onClick={() => nav("/student/annonces")}>
              <Badge badgeContent={unreadCount} color="error" max={99}>
                <NotificationsIcon />
              </Badge>
            </IconButton>

            <IconButton onClick={(e) => setAnchorEl(e.currentTarget)}>
              <Avatar sx={{ bgcolor: darkMode ? "#1E3A8A" : "#2563EB" }}>
                {user?.prenom?.[0] || "E"}
              </Avatar>
            </IconButton>

            <Menu
              anchorEl={anchorEl}
              open={Boolean(anchorEl)}
              onClose={() => setAnchorEl(null)}
            >
              <Box sx={{ px: 2, py: 1 }}>
                <Typography fontWeight="bold">
                  {user?.prenom} {user?.name}
                </Typography>
                <Typography fontSize={13} color="text.secondary">
                  {user?.email}
                </Typography>
              </Box>

              <Divider />

              {/* ✅ PROFIL */}
              <MenuItem onClick={goProfile}>
                <ListItemIcon>
                  <PersonIcon fontSize="small" />
                </ListItemIcon>
                Mon profil
              </MenuItem>

              <Divider />

              <MenuItem onClick={logout} sx={{ color: "error.main" }}>
                Déconnexion
              </MenuItem>
            </Menu>
          </Toolbar>
        </AppBar>

        {/* ================= PAGE ================= */}
        <Box
          sx={{
            p: 4,
            minHeight: "calc(100vh - 64px)",
            backgroundColor: darkMode ? "#0F172A" : "#FFFFFF",

            "& .MuiCard-root": {
              backgroundColor: darkMode ? "#111827" : "#FFFFFF",
              color: darkMode ? "#E5E7EB" : "#111827",
              borderRadius: 3,
            },

            "& .MuiTypography-colorTextSecondary": {
              color: darkMode ? "#9CA3AF" : "#6B7280",
            },
          }}
        >
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}

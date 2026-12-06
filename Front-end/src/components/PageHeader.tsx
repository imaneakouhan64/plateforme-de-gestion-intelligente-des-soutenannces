import { Box, Typography } from "@mui/material";
import { ReactNode } from "react";
import SchoolIcon from "@mui/icons-material/School";

interface PageHeaderProps {
  /** @deprecated Les emojis ne sont plus affichés : utiliser `icon` à la place. */
  emoji?: string;
  icon?: ReactNode;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}

export function PageHeader({ emoji: _emoji, icon, title, subtitle, actions }: PageHeaderProps) {
  return (
    <Box mb={4} sx={{ display: "flex", alignItems: "center", gap: 2 }}>
      <Box
        sx={{
          width: 52,
          height: 52,
          borderRadius: 2,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          bgcolor: "primary.main",
          color: "primary.contrastText",
          flexShrink: 0,
        }}
      >
        {icon ?? <SchoolIcon />}
      </Box>
      <Box>
        <Typography variant="h4" fontWeight="bold">
          {title}
        </Typography>
        {subtitle && (
          <Typography color="text.secondary">{subtitle}</Typography>
        )}
      </Box>
      <Box sx={{ flexGrow: 1 }} />
      {actions}
    </Box>
  );
}

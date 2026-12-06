import { useEffect, useState } from 'react';
import { Alert, AlertTitle, Box, Button, Typography } from '@mui/material';
import CampaignIcon from '@mui/icons-material/Campaign';
import { announcementsService } from '../api/announcements';

interface Announcement {
  id: number;
  title: string;
  content: string;
  attachment: string | null;
  target_role: string;
  published_at: string;
}

/**
 * Bandeau affichant les annonces officielles destinées au rôle courant.
 * `role` : 'student' | 'jury' | 'teacher' | 'admin' (les annonces 'all' sont toujours incluses).
 * Marque automatiquement les annonces comme lues lors de l'affichage.
 */
export default function AnnouncementsBanner({ role }: { role: string }) {
  const [items, setItems] = useState<Announcement[]>([]);

  useEffect(() => {
    const fetchAndMarkAsRead = async () => {
      try {
        const res: any = await announcementsService.list(role);
        const announcements = res.data || [];
        setItems(announcements);

        // Marquer les annonces comme lues
        for (const ann of announcements) {
          await announcementsService.markAsRead(ann.id);
        }
      } catch (e) {
        console.error("Error fetching or marking announcements:", e);
      }
    };
    fetchAndMarkAsRead();
  }, [role]);

  if (!items.length) return null;

  return (
    <Box sx={{ mb: 3, display: 'flex', flexDirection: 'column', gap: 2 }}>
      {items.slice(0, 3).map((a) => (
        <Alert key={a.id} severity="info" icon={<CampaignIcon />}>
          <AlertTitle sx={{ fontWeight: 700 }}>{a.title}</AlertTitle>
          <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', mb: 1 }}>
            {a.content}
          </Typography>
          {a.attachment && (
            <Button size="small" href={announcementsService.downloadAttachment(a.id)} target="_blank">
              Télécharger le document
            </Button>
          )}
        </Alert>
      ))}
    </Box>
  );
}

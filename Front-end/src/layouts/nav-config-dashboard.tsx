import { Label } from 'src/components/label';
import { SvgColor } from 'src/components/svg-color';
import HomeIcon from '@mui/icons-material/Home';
import CalendarMonthIcon from '@mui/icons-material/CalendarMonth';
import CampaignIcon from '@mui/icons-material/Campaign';
import FolderIcon from '@mui/icons-material/Folder';
import PeopleIcon from '@mui/icons-material/People';
import EventBusyIcon from '@mui/icons-material/EventBusy';
import EmojiEventsIcon from '@mui/icons-material/EmojiEvents';

// ----------------------------------------------------------------------

const icon = (name: string) => (
  <SvgColor src={`/assets/icons/navbar/${name}.svg`} />
);

export type NavItem = {
  title: string;
  path: string;
  icon: React.ReactNode;
  info?: React.ReactNode;
};

export const navData: NavItem[] = [
  {
    title: 'Dashboard',
    path: '/app',
    icon: icon('ic-analytics'),
  },

  // ================== ADMIN ==================
  {
    title: 'Salles',
    path: '/app/salles',
    icon:  <HomeIcon sx={{ width: 24, height: 24 }} />, // ou ic-building si tu as
  },
  {
    title: 'Soutenances',
    path: '/app/soutenances',
    icon: <CalendarMonthIcon sx={{ width: 24, height: 24 }} />,
  },
  {
    title: 'Indisponibilités',
    path: '/app/indisponibilites',
    icon: <EventBusyIcon sx={{ width: 24, height: 24 }} />,
  },
  {
    title: 'Annonces',
    path: '/app/annonces',
    icon: <CampaignIcon sx={{ width: 24, height: 24 }} />,
  },
  {
    title: 'Dossiers Soutenance',
    path: '/app/defense-files',
    icon: <FolderIcon sx={{ width: 24, height: 24 }} />,
  },
  {
    title: 'Utilisateurs',
    path: '/app/utilisateurs',
    icon: icon('ic-user'),
    info: (
      <Label color="info" variant="inverted">
        Admin
      </Label>
    ),
  },
  {
    title: 'Étudiants',
    path: '/app/etudiants',
    icon: <PeopleIcon sx={{ width: 24, height: 24 }} />,
  },
  {
    title: 'Délibération',
    path: '/app/deliberation',
    icon: <EmojiEventsIcon sx={{ width: 24, height: 24 }} />,
  },


];

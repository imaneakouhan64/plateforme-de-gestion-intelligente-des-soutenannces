import { useState, useEffect } from 'react';
import GroupsIcon from '@mui/icons-material/Groups';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import SearchIcon from '@mui/icons-material/Search';
import DownloadIcon from '@mui/icons-material/Download';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import { authFetch } from '../utils/authFetch';
import { PageHeader } from '../components/PageHeader';
import { pageStyles } from '../theme/pageStyles';
import { getFiliereLabel, NIVEAUX } from '../constants/filieres';
import './AdminStudentsPage.css';

interface Student {
  id: number;
  prenom: string;
  name: string;
  email: string;
  cin: string;
  cne: string;
  filiere: string;
  niveau: string;
  tel: string;
  has_rapport: boolean;
  has_soutenance: boolean;
  status: string;
  missing_files?: string[] | null;
  soutenance_date?: string;
  soutenance_heure?: string;
  soutenance_salle?: string;
}

interface Stats {
  total_students: number;
  students_with_rapport: number;
  students_not_submitted: number;
  by_filiere: { filiere: string; count: number }[];
  by_niveau: { niveau: string; count: number }[];
}

export default function AdminStudentsPage() {
  const [students, setStudents] = useState<Student[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedFiliere, setSelectedFiliere] = useState('all');
  const [selectedNiveau, setSelectedNiveau] = useState('all');
  const [selectedStatus, setSelectedStatus] = useState('all');

  const fetchStudents = async () => {
    try {
      setLoading(true);
      const token = localStorage.getItem('token');
      
      const params = new URLSearchParams();
      if (selectedFiliere !== 'all') params.append('filiere', selectedFiliere);
      if (selectedNiveau !== 'all') params.append('niveau', selectedNiveau);
      if (selectedStatus !== 'all') params.append('status', selectedStatus);
      if (searchTerm) params.append('search', searchTerm);

      const res = await authFetch(`http://localhost:5000/api/admin/students/?${params.toString()}`, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (res.ok) {
        const data = await res.json();
        setStudents(data.students);
      }
    } catch (error) {
      console.error('Error fetching students:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchStats = async () => {
    try {
      const token = localStorage.getItem('token');
      
      const params = new URLSearchParams();
      if (selectedFiliere !== 'all') params.append('filiere', selectedFiliere);
      if (selectedNiveau !== 'all') params.append('niveau', selectedNiveau);
      if (selectedStatus !== 'all') params.append('status', selectedStatus);
      if (searchTerm) params.append('search', searchTerm);
      // Exclure Master et Data Engineering des stats aussi
      params.append('exclude_filiere', 'Master');
      params.append('exclude_filiere', 'Data Engineering');

      const res = await authFetch(`http://localhost:5000/api/admin/students/stats?${params.toString()}`, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (res.ok) {
        const data = await res.json();
        setStats(data);
      }
    } catch (error) {
      console.error('Error fetching stats:', error);
    }
  };

  useEffect(() => {
    fetchStudents();
    fetchStats();
  }, [selectedFiliere, selectedNiveau, selectedStatus]);

  useEffect(() => {
    const delayDebounceFn = setTimeout(() => {
      fetchStudents();
    }, 300);
    return () => clearTimeout(delayDebounceFn);
  }, [searchTerm]);

  const getStatusBadge = (student: Student) => {
    // Seulement 3 statuts: Déposé, Pas déposé, Incomplet
    let displayStatus = 'Non déposé';
    let badgeClass = 'badge-secondary';

    if (student.status === 'incomplete') {
      displayStatus = 'Incomplet';
      badgeClass = 'badge-warning';
    } else if (student.status === 'submitted' || student.status === 'validated' || student.status === 'complete') {
      displayStatus = 'Déposé';
      badgeClass = 'badge-success';
    } else if (student.status === 'not_submitted') {
      displayStatus = 'Non déposé';
      badgeClass = 'badge-secondary';
    }

    return <span className={`badge ${badgeClass}`}>{displayStatus}</span>;
  };

  const exportToCSV = () => {
    const headers = ['Prénom', 'Nom', 'Email', 'CIN', 'CNE', 'Filière', 'Niveau', 'Statut'];
    const escapeCSV = (value: string | null | undefined) => {
      if (value == null) return '';
      const str = String(value);
      if (str.includes(',') || str.includes('"') || str.includes('\n')) {
        return `"${str.replace(/"/g, '""')}"`;
      }
      return str;
    };
    const csvContent = [
      headers.join(','),
      ...students.map(s => {
        let status = 'Non déposé';
        if (s.status === 'incomplete') {
          status = 'Incomplet';
        } else if (s.status === 'submitted' || s.status === 'validated' || s.status === 'complete') {
          status = 'Déposé';
        }
        return [
          escapeCSV(s.prenom),
          escapeCSV(s.name),
          escapeCSV(s.email),
          escapeCSV(s.cin),
          escapeCSV(s.cne),
          escapeCSV(getFiliereLabel(s.filiere)),
          escapeCSV(s.niveau),
          escapeCSV(status)
        ].join(',');
      })
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `etudiants_${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  const exportToPDF = async () => {
    try {
      const token = localStorage.getItem('token');
      const params = new URLSearchParams();
      if (selectedFiliere !== 'all') params.append('filiere', selectedFiliere);
      if (selectedNiveau !== 'all') params.append('niveau', selectedNiveau);
      if (selectedStatus !== 'all') params.append('status', selectedStatus);
      if (searchTerm) params.append('search', searchTerm);
      // Exclure Master et Data Engineering
      params.append('exclude_filiere', 'Master');
      params.append('exclude_filiere', 'Data Engineering');

      const res = await authFetch(`http://localhost:5000/api/admin/students/export/pdf?${params.toString()}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });

      if (!res.ok) {
        alert('Erreur lors de la génération du PDF');
        return;
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `etudiants_${new Date().toISOString().split('T')[0]}.pdf`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch {
      alert('Erreur de connexion');
    }
  };

  return (
    <div className="admin-students-page">
      <div style={{ padding: '20px' }}>
        <PageHeader
          icon={<GroupsIcon />}
          title="Gestion des Étudiants"
          subtitle={`${students.length} étudiants affichés`}
        />
      </div>

      <main className="container">
        {/* Statistiques */}
        {stats && (
          <div className="stats-section">
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-icon"><GroupsIcon fontSize="large" /></div>
                <div className="stat-info">
                  <div className="stat-value">{stats.total_students}</div>
                  <div className="stat-label">Total Étudiants</div>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon"><CheckCircleIcon fontSize="large" /></div>
                <div className="stat-info">
                  <div className="stat-value">{stats.students_with_rapport}</div>
                  <div className="stat-label">Ont déposé</div>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon"><WarningAmberIcon fontSize="large" /></div>
                <div className="stat-info">
                  <div className="stat-value">{stats.students_not_submitted}</div>
                  <div className="stat-label">Pas déposé</div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Filtres */}
        <div className="filters-section">
          <div className="search-bar">
            <span className="search-icon"><SearchIcon fontSize="small" /></span>
            <input
              type="text"
              placeholder="Rechercher par nom, email, CIN, CNE..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
          </div>

          <div className="filter-buttons">
            <select
              value={selectedFiliere}
              onChange={(e) => setSelectedFiliere(e.target.value)}
              className="filter-select"
            >
              <option value="all">Toutes les filières</option>
              {stats?.by_filiere.map((f) => (
                <option key={f.filiere} value={f.filiere}>
                  {getFiliereLabel(f.filiere)} ({f.count})
                </option>
              ))}
            </select>

            <select
              value={selectedNiveau}
              onChange={(e) => setSelectedNiveau(e.target.value)}
              className="filter-select"
            >
              <option value="all">Tous les niveaux</option>
              {NIVEAUX.map((niveau) => {
                const count = stats?.by_niveau.find(n => n.niveau === niveau.value)?.count || 0;
                return (
                  <option key={niveau.value} value={niveau.value}>
                    {niveau.label} ({count})
                  </option>
                );
              })}
            </select>

            <select
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              className="filter-select"
            >
              <option value="all">Tous les statuts</option>
              <option value="submitted">Complet</option>
              <option value="not_submitted">Pas déposé</option>
              <option value="incomplete">Incomplet</option>
            </select>

            <button onClick={exportToCSV} className="export-btn">
              <DownloadIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Exporter CSV
            </button>
            <button onClick={exportToPDF} className="export-btn">
              <PictureAsPdfIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Exporter PDF
            </button>
          </div>
        </div>

        {/* Tableau des étudiants */}
        {loading ? (
          <div className="loading-container">
            <div className="loader" />
            <p>Chargement des étudiants...</p>
          </div>
        ) : (
          <div className="table-section">
            <h2 className="section-title">Liste des Étudiants ({students.length})</h2>

            <div className="table-container">
              <table className="users-table">
                <thead>
                  <tr>
                    <th>Nom & Prénom</th>
                    <th>Email</th>
                    <th>CIN / CNE</th>
                    <th>Filière</th>
                    <th>Niveau</th>
                    <th>Statut</th>
                    <th>Dossier manquant</th>
                    <th>Date soutenance</th>
                  </tr>
                </thead>
                <tbody>
                  {students.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="no-data">
                        Aucun étudiant trouvé
                      </td>
                    </tr>
                  ) : (
                    students.map((student) => (
                      <tr key={student.id}>
                        <td>
                          <div className="user-cell">
                            <div className="avatar-small">
                              {student.prenom[0]}{student.name[0]}
                            </div>
                            <div>
                              <div className="user-fullname">
                                {student.prenom} {student.name}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="user-email-cell">{student.email}</td>
                        <td>
                          <div className="user-fullname">{student.cin}</div>
                          <small className="user-email-cell">{student.cne}</small>
                        </td>
                        <td>{getFiliereLabel(student.filiere) || 'N/A'}</td>
                        <td>{student.niveau ? student.niveau.replace('1ere annee', '1ère année').replace('2eme annee', '2ème année').replace('3eme annee', '3ème année') : 'N/A'}</td>
                        <td>{getStatusBadge(student)}</td>
                        <td className="missing-files-cell">
                          {student.missing_files == null ? (
                            <span style={{ color: '#9e9e9e' }}>—</span>
                          ) : student.missing_files.length > 0 ? (
                            <div>
                              <span style={{ color: '#c62828', fontWeight: 500, display: 'block', marginBottom: '4px' }}>
                                {student.missing_files.length} fichier(s) manquant(s):
                              </span>
                              <ul style={{
                                margin: 0,
                                paddingLeft: '16px',
                                fontSize: '0.85rem',
                                color: '#555',
                                maxHeight: '140px',
                                overflowY: 'auto',
                              }}>
                                {student.missing_files.map((f, idx) => (
                                  <li key={idx}>{f}</li>
                                ))}
                              </ul>
                            </div>
                          ) : (
                            <span style={{ color: '#2e7d32', fontWeight: 500 }}>Complet</span>
                          )}
                        </td>
                        <td>
                          {student.soutenance_date ? (
                            <div>
                              <div>{student.soutenance_date}</div>
                              <small>{student.soutenance_heure} - {student.soutenance_salle}</small>
                            </div>
                          ) : (
                            <span className="no-soutenance">-</span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

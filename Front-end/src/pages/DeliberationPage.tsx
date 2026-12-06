import { useState, useEffect, useCallback } from 'react';
import EmojiEventsIcon from '@mui/icons-material/EmojiEvents';
import PeopleIcon from '@mui/icons-material/People';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import WorkspacePremiumIcon from '@mui/icons-material/WorkspacePremium';
import DownloadIcon from '@mui/icons-material/Download';
import PictureAsPdfIcon from '@mui/icons-material/PictureAsPdf';
import EventIcon from '@mui/icons-material/Event';
import GavelIcon from '@mui/icons-material/Gavel';
import { getPromotionDeliberation, validateDeliberation } from '../api/ai';
import { authFetch } from '../utils/authFetch';
import { PageHeader } from '../components/PageHeader';
import { getFiliereLabel, NIVEAUX, FILIERES } from '../constants/filieres';
import './AdminStudentsPage.css';

interface DeliberationRow {
  student_id: number;
  student_name: string;
  filiere: string;
  note_finale: number;
  mention: string;
  decision: string;
  rang: number;
}

interface DeliberationResult {
  total_candidats: number;
  moyenne_promotion: number;
  taux_reussite_pourcent: number;
  major_de_promotion: DeliberationRow | null;
  resultats_detailles: DeliberationRow[];
  soutenances_sans_note?: { student_name?: string; student_id?: number }[];
}

const API_BASE = `http://${window.location.hostname}:5000`;

function mentionColor(mention: string): string {
  switch (mention) {
    case 'Très Bien': return '#2e7d32';
    case 'Bien': return '#1565c0';
    case 'Assez Bien': return '#ef6c00';
    case 'Passable': return '#c62828';
    default: return '#616161';
  }
}

export default function DeliberationPage() {
  const [result, setResult] = useState<DeliberationResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedFiliere, setSelectedFiliere] = useState('all');
  const [selectedNiveau, setSelectedNiveau] = useState('all');
  const [selectedDate, setSelectedDate] = useState('');
  const [validating, setValidating] = useState(false);
  const [validatedMsg, setValidatedMsg] = useState('');

  const fetchDeliberation = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const params: { filiere?: string; niveau?: string; date?: string } = {};
      if (selectedFiliere !== 'all') params.filiere = selectedFiliere;
      if (selectedNiveau !== 'all') params.niveau = selectedNiveau;
      if (selectedDate) params.date = selectedDate;
      const res = await getPromotionDeliberation(params);
      setResult(res.data?.promotion_deliberation || null);
    } catch (e: any) {
      setError(e?.response?.data?.message || 'Erreur lors du calcul de la délibération');
      setResult(null);
    } finally {
      setLoading(false);
    }
  }, [selectedFiliere, selectedNiveau, selectedDate]);

  useEffect(() => {
    fetchDeliberation();
  }, [fetchDeliberation]);

  const downloadFile = async (path: string, filename: string) => {
    try {
      const res = await authFetch(`${API_BASE}${path}`);
      if (!res.ok) {
        alert('Erreur lors du téléchargement');
        return;
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch {
      alert('Erreur de connexion');
    }
  };

  const exportParams = () => {
    const q = new URLSearchParams();
    if (selectedFiliere !== 'all') q.set('filiere', selectedFiliere);
    if (selectedNiveau !== 'all') q.set('niveau', selectedNiveau);
    if (selectedDate) q.set('date', selectedDate);
    return q.toString();
  };

  const exportExcel = () =>
    downloadFile(`/api/ai/deliberation/export.xlsx?${exportParams()}`, `deliberation_${new Date().toISOString().split('T')[0]}.xlsx`);

  const exportICS = () =>
    downloadFile(`/api/ai/deliberation/ics?${exportParams()}`, `soutenances_${new Date().toISOString().split('T')[0]}.ics`);

  const handleValidate = async () => {
    if (!window.confirm('Valider officiellement cette délibération ? Elle sera enregistrée dans le registre officiel.')) return;
    try {
      setValidating(true);
      setValidatedMsg('');
      const payload: { filiere?: string; niveau?: string; date_soutenance?: string } = {};
      if (selectedFiliere !== 'all') payload.filiere = selectedFiliere;
      if (selectedNiveau !== 'all') payload.niveau = selectedNiveau;
      if (selectedDate) payload.date_soutenance = selectedDate;
      const res = await validateDeliberation(payload);
      setValidatedMsg(`Délibération validée et enregistrée (réf. #${res.data?.record_id || '—'})`);
    } catch (e: any) {
      setValidatedMsg(e?.response?.data?.error || 'Erreur lors de la validation');
    } finally {
      setValidating(false);
    }
  };

  const rows = result?.resultats_detailles || [];
  const pending = result?.soutenances_sans_note || [];

  return (
    <div className="admin-students-page">
      <div style={{ padding: '20px' }}>
        <PageHeader
          icon={<EmojiEventsIcon />}
          title="Délibération de la Promotion"
          subtitle="Mentions, classements et résultats officiels"
        />
      </div>

      <main className="container">
        {/* Filtres */}
        <div className="filters-section">
          <div className="filter-buttons">
            <select
              value={selectedFiliere}
              onChange={(e) => setSelectedFiliere(e.target.value)}
              className="filter-select"
            >
              <option value="all">Toutes les filières</option>
              {FILIERES.map((f) => (
                <option key={f.value} value={f.value}>{f.label}</option>
              ))}
            </select>

            <select
              value={selectedNiveau}
              onChange={(e) => setSelectedNiveau(e.target.value)}
              className="filter-select"
            >
              <option value="all">Tous les niveaux</option>
              {NIVEAUX.map((n) => (
                <option key={n.value} value={n.value}>{n.label}</option>
              ))}
            </select>

            <input
              type="date"
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="filter-select"
              title="Filtrer par date de soutenance"
            />
            {selectedDate && (
              <button onClick={() => setSelectedDate('')} className="export-btn">
                <EventIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Toutes dates
              </button>
            )}

            <button onClick={exportExcel} className="export-btn" disabled={!rows.length}>
              <DownloadIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Exporter Excel
            </button>
            <button onClick={exportICS} className="export-btn">
              <EventIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />Exporter ICS
            </button>
            <button onClick={handleValidate} className="export-btn" disabled={validating || !rows.length}>
              <GavelIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 0.5 }} />
              {validating ? 'Validation...' : 'Valider la délibération'}
            </button>
          </div>
          {validatedMsg && (
            <p style={{ margin: '0.5rem 0 0', fontSize: '0.9rem', color: validatedMsg.includes('enregistrée') ? '#2e7d32' : '#c62828' }}>
              {validatedMsg}
            </p>
          )}
        </div>

        {/* Statistiques */}
        {result && !loading && (
          <div className="stats-section">
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-icon"><PeopleIcon fontSize="large" /></div>
                <div className="stat-info">
                  <div className="stat-value">{result.total_candidats}</div>
                  <div className="stat-label">Candidats évalués</div>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon"><TrendingUpIcon fontSize="large" /></div>
                <div className="stat-info">
                  <div className="stat-value">{result.moyenne_promotion}/20</div>
                  <div className="stat-label">Moyenne de la promotion</div>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon"><WorkspacePremiumIcon fontSize="large" /></div>
                <div className="stat-info">
                  <div className="stat-value">{result.taux_reussite_pourcent}%</div>
                  <div className="stat-label">Taux de réussite</div>
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-icon"><EmojiEventsIcon fontSize="large" /></div>
                <div className="stat-info">
                  <div className="stat-value" style={{ fontSize: '1.2rem' }}>
                    {result.major_de_promotion ? result.major_de_promotion.student_name : '—'}
                  </div>
                  <div className="stat-label">
                    Major de promotion{result.major_de_promotion ? ` (${result.major_de_promotion.note_finale}/20)` : ''}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Tableau des résultats */}
        <div className="table-section">
          <h2 className="section-title">Résultats de la délibération ({rows.length})</h2>

          {loading ? (
            <div className="loading-container">
              <div className="loader" />
              <p>Calcul de la délibération...</p>
            </div>
          ) : error ? (
            <div className="table-container">
              <p className="no-data">{error}</p>
            </div>
          ) : (
            <div className="table-container">
              <table className="users-table">
                <thead>
                  <tr>
                    <th>Rang</th>
                    <th>Étudiant</th>
                    <th>Filière</th>
                    <th>Note /20</th>
                    <th>Mention</th>
                    <th>Décision</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="no-data">
                        Aucun résultat — aucune évaluation validée pour ces critères
                      </td>
                    </tr>
                  ) : (
                    rows.map((row) => (
                      <tr key={row.student_id}>
                        <td>
                          <strong>#{row.rang}</strong>
                        </td>
                        <td>
                          <div className="user-cell">
                            <div className="avatar-small">
                              {row.student_name?.[0] || '?'}
                            </div>
                            <div className="user-fullname">{row.student_name}</div>
                          </div>
                        </td>
                        <td>{getFiliereLabel(row.filiere) || row.filiere}</td>
                        <td><strong>{row.note_finale}</strong></td>
                        <td>
                          <span style={{ color: mentionColor(row.mention), fontWeight: 600 }}>
                            {row.mention}
                          </span>
                        </td>
                        <td>
                          <span style={{
                            color: row.decision === 'Validé' ? '#2e7d32' : '#c62828',
                            fontWeight: 500,
                          }}>
                            {row.decision}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Soutenances sans note */}
        {!loading && pending.length > 0 && (
          <div className="table-section" style={{ marginTop: '1.5rem' }}>
            <h2 className="section-title">Soutenances sans note ({pending.length})</h2>
            <div className="table-container">
              <table className="users-table">
                <tbody>
                  {pending.map((s: any, idx: number) => (
                    <tr key={idx}>
                      <td>{s.student_name || s.etudiant_nom || `Étudiant #${s.student_id}`}</td>
                      <td style={{ color: '#c62828' }}>En attente d'évaluation</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <div style={{ marginTop: '2rem', padding: '1rem', background: '#fff', borderRadius: 12, fontSize: '0.85rem', color: '#666' }}>
          <PictureAsPdfIcon fontSize="small" sx={{ verticalAlign: 'middle', mr: 1 }} />
          La délibération est calculée automatiquement depuis les évaluations validées par les jurys.
          Les mentions suivent la grille officielle : Très Bien (16+), Bien (14+), Assez Bien (12+), Passable (10+), Ajourné (&lt;10).
        </div>
      </main>
    </div>
  );
}

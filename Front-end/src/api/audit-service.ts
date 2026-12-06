// Types partagés pour l'affichage du résultat d'audit du jury.
// L'audit réel est lancé via POST /api/jury/evaluation/<rapport_id>/audit-async.

export interface AnalysisResult {
  summary: string;
  layout_validation: {
    score: string;
    issues: string[];
  };
  content_validation: {
    score: string;
    strengths: string[];
    weaknesses: string[];
    general_comment: string;
  };
}

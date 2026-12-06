// Liste canonique des filières ENSIASD Taroudant.
// value = code stocké en base, label = nom officiel affiché.
export interface Filiere {
  value: string;
  label: string;
}

export const FILIERES: Filiere[] = [
  { value: "SITCN", label: "Ingénierie spécialisée en Cybersécurité (SITCN)" },
  { value: "IL", label: "Développement Logiciel (IL)" },
  { value: "MGSI", label: "Management des Systèmes d'Information (MGSI)" },
  { value: "SDBDIA", label: "Sciences des Données, Big Data & IA (SDBDIA)" },
  { value: "DEIS", label: "Data Engineering and Intelligent Systems (DEIS)" },
  { value: "MIDIA", label: "Master Ingénierie des Données et Intelligence Artificielle (MIDIA)" },
  { value: "MSSIC", label: "Master Sécurité des Systèmes Intelligents et Cyberdéfense (MSSIC)" },
];

export const FILIERES_CODES = FILIERES.map((f) => f.value);

const FILIERE_LABELS: Record<string, string> = Object.fromEntries(
  FILIERES.map((f) => [f.value, f.label])
);

/** Retourne le nom officiel d'une filière (code ou libellé complet). */
export function getFiliereLabel(filiere?: string | null): string {
  if (!filiere) return "";
  return FILIERE_LABELS[filiere] ?? filiere;
}

/** Niveaux utilisés dans toute l'application. */
export const NIVEAUX = [
  { value: "S3", label: "S3" },
  { value: "S5", label: "S5" },
  { value: "S6", label: "S6" },
  { value: "S7", label: "S7" },
  { value: "M1", label: "M1" },
  { value: "M2", label: "M2" },
];

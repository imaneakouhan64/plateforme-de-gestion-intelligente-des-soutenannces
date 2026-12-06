export const getStatusColor = (status: string | null): "success" | "warning" | "error" | "default" => {
  switch (status) {
    case "complete":
    case "validated":
      return "success";
    case "incomplete":
      return "warning";
    case "rejected":
      return "error";
    default:
      return "default";
  }
};

export const getStatusLabel = (status: string | null): string => {
  switch (status) {
    case "complete":
      return "Complet";
    case "incomplete":
      return "Incomplet";
    case "validated":
      return "Validé";
    case "rejected":
      return "Rejeté";
    case "pending":
      return "Non déposé";
    default:
      return "Non déposé";
  }
};

// Statuts de vérification des documents (différents des statuts de dossier)
export const getVerificationStatusLabel = (status: string | null): string => {
  switch (status) {
    case "approved":
      return "Conforme";
    case "rejected":
      return "Rejeté";
    case "needs_revision":
      return "À corriger";
    case "pending":
      return "Non vérifié";
    default:
      return "Non vérifié";
  }
};

export const getVerificationStatusColor = (status: string | null): "success" | "warning" | "error" | "default" => {
  switch (status) {
    case "approved":
      return "success";
    case "rejected":
      return "error";
    case "needs_revision":
      return "warning";
    case "pending":
      return "default";
    default:
      return "default";
  }
};

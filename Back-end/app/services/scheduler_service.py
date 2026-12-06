"""
Moteur de Planification Intelligente et Multi-Contraintes (Google OR-Tools CP-SAT)
Résout l'affectation optimale globale du triplet (Créneau, Salle, Jury)
"""
from typing import List, Dict, Any, Optional
from ortools.sat.python import cp_model


class SmartScheduler:
    """
    Solveur CP-SAT pour la planification sans conflit des soutenances.
    
    Contraintes dures :
    1. Une soutenance a exactement 1 créneau et 1 salle.
    2. Une salle ne peut accueillir qu'une seule soutenance sur un même créneau.
    3. Un enseignant/jury ne peut être affecté qu'à au maximum 1 soutenance sur un même créneau.
    4. L'encadrant du stage ne peut pas faire partie du jury examinateur (président/examinateur).
    
    Optimisation (Fonction objectif) :
    - Regroupement des créneaux d'un même enseignant pour éviter les déplacements inutiles.
    """

    def __init__(self):
        """Initialise le service de rappels automatiques (APScheduler)."""
        self.model = cp_model.CpModel()
        self.solver = cp_model.CpSolver()

    def solve(
        self,
        soutenances: List[Dict[str, Any]],
        salles: List[Dict[str, Any]],
        creneaux: List[Dict[str, Any]],
        professeurs: List[Dict[str, Any]],
        nb_jurys_par_soutenance: int = 2,
        indisponibilites: Optional[Dict[int, set]] = None,
        matching_scores: Optional[Dict[int, Dict[int, float]]] = None,
        lunch_break: bool = True
    ) -> Optional[Dict[str, Any]]:
        """
        soutenances: [{'id': 1, 'etudiant_id': 10, 'encadrant_id': 5, 'titre': '...'}]
        salles: [{'id': 1, 'name': 'Amphi A'}]
        creneaux: [{'id': 1, 'date': '2026-06-15', 'heure': '09:00', 'duree': 45}]
        professeurs: [{'id': 5, 'name': 'Pr. Alami'}]
        indisponibilites: {teacher_id: {creneau_id, ...}} — créneaux où le prof est bloqué
        matching_scores: {soutenance_id: {professeur_id: score}} — scores IA de compatibilité
        lunch_break: si True, bloque les créneaux 12:00-14:00
        """
        if not soutenances or not salles or not creneaux:
            return None

        # Variables de décision
        # x[s, r, c] == 1 si soutenance s a lieu dans salle r au créneau c
        x = {}
        for s in soutenances:
            for r in salles:
                for c in creneaux:
                    x[(s['id'], r['id'], c['id'])] = self.model.NewBoolVar(
                        f"x_s{s['id']}_r{r['id']}_c{c['id']}"
                    )

        # y[s, p] == 1 si le professeur p est membre du jury pour soutenance s
        y = {}
        for s in soutenances:
            for p in professeurs:
                y[(s['id'], p['id'])] = self.model.NewBoolVar(f"y_s{s['id']}_p{p['id']}")

        # 1. Chaque soutenance est planifiée exactement UNE fois (1 salle, 1 créneau)
        for s in soutenances:
            self.model.Add(
                sum(x[(s['id'], r['id'], c['id'])] for r in salles for c in creneaux) == 1
            )

        # 2. Une salle accueille au maximum 1 soutenance par créneau
        for r in salles:
            for c in creneaux:
                self.model.Add(
                    sum(x[(s['id'], r['id'], c['id'])] for s in soutenances) <= 1
                )

        # 3. Chaque soutenance a le nombre requis de jurys
        for s in soutenances:
            self.model.Add(
                sum(y[(s['id'], p['id'])] for p in professeurs) == nb_jurys_par_soutenance
            )

        # 4. Règle académique : l'encadrant ne peut PAS être juré de son propre étudiant
        for s in soutenances:
            encadrant_id = s.get('encadrant_id')
            if encadrant_id and any(p['id'] == encadrant_id for p in professeurs):
                self.model.Add(y[(s['id'], encadrant_id)] == 0)

        # Variables auxiliaires : s_at_c[(s_id, c_id)] == 1 si la soutenance s
        # est planifiée sur le créneau c (quelle que soit la salle).
        s_at_c = {}
        for s in soutenances:
            for c in creneaux:
                var = self.model.NewBoolVar(f"s{s['id']}_at_c{c['id']}")
                self.model.Add(
                    var == sum(x[(s['id'], r['id'], c['id'])] for r in salles)
                )
                s_at_c[(s['id'], c['id'])] = var

        # 5. Pas de double réservation d'un enseignant sur le même créneau
        # Un prof p ne peut pas être juré de deux soutenances ayant lieu au même créneau c
        for p in professeurs:
            for c in creneaux:
                participations_au_creneau = []
                for s in soutenances:
                    # p_participates_s_c = y[s, p] AND s_at_c
                    p_participates = self.model.NewBoolVar(f"p{p['id']}_s{s['id']}_c{c['id']}")
                    self.model.AddMultiplicationEquality(
                        p_participates, [y[(s['id'], p['id'])], s_at_c[(s['id'], c['id'])]]
                    )
                    participations_au_creneau.append(p_participates)

                self.model.Add(sum(participations_au_creneau) <= 1)

        # 6. Indisponibilités déclarées : un prof bloqué sur un créneau
        # ne peut être juré d'AUCUNE soutenance planifiée sur ce créneau.
        if indisponibilites:
            for p_id, blocked_creneaux in indisponibilites.items():
                if p_id not in {p['id'] for p in professeurs}:
                    continue
                for c_id in blocked_creneaux:
                    c = next((c for c in creneaux if c['id'] == c_id), None)
                    if c is None:
                        continue
                    for s in soutenances:
                        # y[s,p] + s_at_c <= 1 => interdit la combinaison
                        self.model.Add(
                            y[(s['id'], p_id)] + s_at_c[(s['id'], c['id'])] <= 1
                        )

        # 7. Pause déjeuner : bloquer les créneaux 12:00-14:00 si lunch_break=True
        if lunch_break:
            lunch_creneaux = []
            for c in creneaux:
                heure = c.get('heure', '')
                if '12:' in heure or '13:' in heure or '14:' in heure:
                    lunch_creneaux.append(c['id'])
            
            if lunch_creneaux:
                for s in soutenances:
                    for c_id in lunch_creneaux:
                        c = next((c for c in creneaux if c['id'] == c_id), None)
                        if c:
                            # Interdire toute soutenance sur ce créneau
                            self.model.Add(s_at_c[(s['id'], c['id'])] == 0)

        # 8. Charge maximale : 6 soutenances maximum par professeur et par jour
        # (toutes les soutenances du lot partagent la même date)
        MAX_PAR_PROF_PAR_JOUR = 6
        for p in professeurs:
            self.model.Add(
                sum(y[(s['id'], p['id'])] for s in soutenances) <= MAX_PAR_PROF_PAR_JOUR
            )

        # 9. Fonction objectif : maximiser les scores de matching IA
        if matching_scores:
            objective_terms = []
            for s in soutenances:
                s_id = s['id']
                if s_id in matching_scores:
                    for p in professeurs:
                        p_id = p['id']
                        score = matching_scores[s_id].get(p_id, 0)
                        if score > 0:
                            # Pour booléen y[s,p] et score: contribution = score * y[s,p]
                            # Comme y est booléen (0 ou 1), on peut utiliser directement:
                            # objective += score * y[s,p]
                            # CP-SAT accepte les coefficients entiers, donc on multiplie par 100 pour éviter les décimales
                            objective_terms.append(int(score * 100) * y[(s['id'], p['id'])])
            
            if objective_terms:
                # Maximiser la somme des scores
                self.model.Maximize(sum(objective_terms))

        # Résolution
        self.solver.parameters.max_time_in_seconds = 10.0
        status = self.solver.Solve(self.model)

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None

        # Extraction des résultats
        planning = []
        for s in soutenances:
            assigned_room = None
            assigned_slot = None
            for r in salles:
                for c in creneaux:
                    if self.solver.Value(x[(s['id'], r['id'], c['id'])]) == 1:
                        assigned_room = r
                        assigned_slot = c
                        break

            assigned_jury = [
                p for p in professeurs if self.solver.Value(y[(s['id'], p['id'])]) == 1
            ]

            planning.append({
                "soutenance_id": s['id'],
                "titre": s.get('titre', f"Soutenance {s['id']}"),
                "etudiant_id": s.get('etudiant_id'),
                "salle": assigned_room,
                "creneau": assigned_slot,
                "jury": assigned_jury
            })

        return {
            "status": "success",
            "statut_solveur": "OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE",
            "planning": planning
        }

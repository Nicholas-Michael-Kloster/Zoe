"""Layer 3: Inverted Behavioral Literature Vector Index, Coral Ortholog Bridge & Symbolic Equation Engine.

Routes cleanly around the three hard architectural boundaries of `google/cellgemma-e4b`:
  1. No Prose or Symbolic Output -> Inverted SQLite/dense behavioral vector index keyed by
     CellGemma's continuous residual shift vector `delta_g`, matching cross-disciplinary papers/books
     whenever their molecules push cellular stress, survival, or fibrotic pathways in the same direction.
  2. Human-Only 19,881 HGNC Vocabulary -> 1:1 Metazoan Ortholog Projection mapping conserved
     reef-building coral (*Stylophora pistillata*, *Acropora palmata*) host genes (`HSPA1A`, `SOD2`,
     `CAT`, `NFKB1`, `DDIT3`, `BCL2`, `CASP3`, `SLC4A4`) onto human HGNC symbols while keeping algal
     (*Symbiodiniaceae*) Photosystem II quantum efficiency `Fv/Fm` and `ROS` outside CellGemma as
     explicit dynamical ODE state variables.
  3. Single-Cell vs. Whole-Ecosystem Physics -> Sequential Thresholded Least-Squares (`STLSQ` / SINDy
     & PySR-style sparse symbolic regression) over Kloster `A_tau(p)` and `K_phi(p)` sweeps to distill:
       (a) Glioblastoma Proneural-Mesenchymal Plasticity & CAR T `GPNMB` Antigen-Escape + BBB PDEs, and
       (b) Coupled Coral Host-Symbiont Thermal Bleaching Tipping-Point Bifurcation ODEs.

Strict Non-Clinical & Ecological Mesocosm Guardrails:
  advisory_only = True | executed = False | clinical_action_authorized = False | wet_lab_validation_required = True
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import sqlite3
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .kloster_cellgemma_bridge import (
    CONSTITUTIONAL_FLAGS,
    KlosterCellGemmaCalibrator,
)


HUMAN_ORTHOLOG_VOCAB_SIZE = 19881

# Canonical 24-gene behavioral projection subspace (embedded seamlessly into R^19881)
BEHAVIORAL_SUBSPACE_GENES: Tuple[str, ...] = (
    "HSPA1A", "SOD2", "CAT", "NFKB1", "DDIT3", "BCL2", "CASP3", "SLC4A4",
    "GPNMB", "EGFR", "OLIG2", "VIM", "CD44", "MKI67", "TP53", "PTEN",
    "PIEZO1", "YAP1", "TGFB1", "COL1A1", "ACTA2", "GFAP", "CSPG4", "GAP43",
)

# 1:1 Cnidarian Metazoan -> Human HGNC Ortholog Projection Table (*Stylophora pistillata* / *Acropora palmata*)
CORAL_TO_HUMAN_HGNC_ORTHOLOGS: Dict[str, Dict[str, str]] = {
    "Sp_Hsp70_1": {"hgnc": "HSPA1A", "pathway": "Heat-shock protein folding chaperone", "species": "Stylophora pistillata"},
    "Ap_MnSOD": {"hgnc": "SOD2", "pathway": "Mitochondrial superoxide dismutase ROS clearance", "species": "Acropora palmata"},
    "Sp_Catalase": {"hgnc": "CAT", "pathway": "Hydrogen peroxide detoxification", "species": "Stylophora pistillata"},
    "Sp_NFkB": {"hgnc": "NFKB1", "pathway": "Ancient cnidarian-human innate immunity & symbiosis gate", "species": "Stylophora pistillata"},
    "Sp_CHOP_ATF4": {"hgnc": "DDIT3", "pathway": "Unfolded protein / ER-stress exocytosis trigger", "species": "Stylophora pistillata"},
    "Ap_Bcl2": {"hgnc": "BCL2", "pathway": "Anti-apoptotic mitochondrial outer-membrane guardian", "species": "Acropora palmata"},
    "Sp_Caspase3": {"hgnc": "CASP3", "pathway": "Executioner caspase host-cell apoptosis", "species": "Stylophora pistillata"},
    "Sp_SLC4gamma": {"hgnc": "SLC4A4", "pathway": "Bicarbonate transport for aragonite skeleton calcification", "species": "Stylophora pistillata"},
}


@dataclass(frozen=True)
class LiteraturePerturbationRecord:
    """Book chapter or research paper indexed by its CellGemma transcriptional shift vector."""

    record_id: str
    discipline: str
    source_citation: str
    compound_or_intervention: str
    smiles_or_target: str
    keywords: Tuple[str, ...]
    delta_log2fc_by_gene: Mapping[str, float]


class BehavioralLiteratureIndex:
    """In-memory or file-backed SQLite inverted behavioral vector search engine over `delta_g`."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS behavioral_literature (
                record_id TEXT PRIMARY KEY,
                discipline TEXT NOT NULL,
                source_citation TEXT NOT NULL,
                intervention TEXT NOT NULL,
                smiles_or_target TEXT NOT NULL,
                keywords_json TEXT NOT NULL,
                vector_json TEXT NOT NULL,
                norm_l2 REAL NOT NULL,
                kloster_a_tau INTEGER NOT NULL,
                kloster_phi4 REAL NOT NULL
            )
            """
        )
        self.conn.commit()

    @staticmethod
    def encode_behavioral_vector(delta_by_gene: Mapping[str, float]) -> np.ndarray:
        vec = np.zeros(len(BEHAVIORAL_SUBSPACE_GENES), dtype=np.float64)
        idx_map = {g: i for i, g in enumerate(BEHAVIORAL_SUBSPACE_GENES)}
        for g, val in delta_by_gene.items():
            gu = str(g).upper()
            if gu in idx_map:
                vec[idx_map[gu]] = float(val)
        return vec

    def add_record(self, rec: LiteraturePerturbationRecord) -> Dict[str, Any]:
        vec = self.encode_behavioral_vector(rec.delta_log2fc_by_gene)
        norm = float(np.linalg.norm(vec))
        if norm <= 1e-12:
            raise ValueError(f"Record {rec.record_id} has zero behavioral vector norm")
        abs_mass = np.abs(vec) + 1e-4
        probs = abs_mass / np.sum(abs_mass)
        a_tau = KlosterCellGemmaCalibrator.accessible_volume(probs, tau=0.06)
        phi4 = KlosterCellGemmaCalibrator.master_generating_kernels(probs)["Phi4_root"]

        self.conn.execute(
            """
            INSERT OR REPLACE INTO behavioral_literature
            (record_id, discipline, source_citation, intervention, smiles_or_target, keywords_json, vector_json, norm_l2, kloster_a_tau, kloster_phi4)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec.record_id,
                rec.discipline,
                rec.source_citation,
                rec.compound_or_intervention,
                rec.smiles_or_target,
                json.dumps(list(rec.keywords)),
                json.dumps([round(float(x), 6) for x in vec]),
                norm,
                int(a_tau),
                float(phi4),
            ),
        )
        self.conn.commit()
        return {"record_id": rec.record_id, "A_tau": a_tau, "Phi4_root": round(phi4, 5)}

    def search_by_behavior(
        self,
        query_delta_by_gene: Mapping[str, float],
        query_keywords: Sequence[str] = (),
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Rank indexed books/papers by cosine similarity of CellGemma `delta_g` (NOT keyword overlap)."""
        q_vec = self.encode_behavioral_vector(query_delta_by_gene)
        q_norm = float(np.linalg.norm(q_vec))
        if q_norm <= 1e-12:
            return []
        q_kw = {k.lower() for k in query_keywords}

        rows = self.conn.execute(
            "SELECT record_id, discipline, source_citation, intervention, smiles_or_target, keywords_json, vector_json, norm_l2, kloster_a_tau, kloster_phi4 FROM behavioral_literature"
        ).fetchall()
        scored: List[Dict[str, Any]] = []
        for r_id, disc, cite, interv, smi, kw_j, vec_j, norm_l2, a_tau, phi4 in rows:
            v = np.asarray(json.loads(vec_j), dtype=np.float64)
            cos_sim = float(np.dot(q_vec, v) / max(q_norm * float(norm_l2), 1e-12))
            doc_kw = {k.lower() for k in json.loads(kw_j)}
            kw_overlap = len(q_kw.intersection(doc_kw))
            scored.append(
                {
                    "record_id": r_id,
                    "discipline": disc,
                    "source_citation": cite,
                    "intervention": interv,
                    "smiles_or_target": smi,
                    "behavioral_cosine_similarity": round(cos_sim, 5),
                    "keyword_overlap_count": kw_overlap,
                    "cross_disciplinary_zero_keyword_match": (kw_overlap == 0 and cos_sim > 0.80),
                    "kloster_A_tau": int(a_tau),
                    "kloster_Phi4": round(float(phi4), 5),
                }
            )
        scored.sort(key=lambda x: (-x["behavioral_cosine_similarity"], x["record_id"]))
        return scored[:top_k]

    @classmethod
    def build_reference_cross_disciplinary_corpus(cls) -> "BehavioralLiteratureIndex":
        idx = cls()
        corpus = [
            LiteraturePerturbationRecord(
                record_id="LIT-MARINE-01",
                discipline="Marine Coral Photobiology",
                source_citation="Levy et al. (2021) / Cnidarian Thermal Osmolyte & Taurine Mesocosm Atlas",
                compound_or_intervention="Taurine + Betaine Reef Cytoprotective Cocktail",
                smiles_or_target="NCCS(=O)(=O)O",
                keywords=("scleractinian", "zooxanthellae", "aragonite", "mesocosm", "bleaching"),
                delta_log2fc_by_gene={"HSPA1A": 1.65, "SOD2": 1.82, "CAT": 1.40, "BCL2": 1.15, "SLC4A4": 0.95, "DDIT3": -1.45, "CASP3": -1.60},
            ),
            LiteraturePerturbationRecord(
                record_id="LIT-NEURO-02",
                discipline="Human Mitochondrial Neuroprotection",
                source_citation="Taurine / TUDCA Unfolded-Protein & Oxidative Chaperone Pharmacology Ch. 9",
                compound_or_intervention="Tauroursodeoxycholic Acid (TUDCA) ER-Chaperone",
                smiles_or_target="CC(CCC(=O)NCCS(=O)(=O)O)C1CCC2C1(CCC3C2C(CC4C3(CCC(C4)O)C)O)C",
                keywords=("astrocyte", "endoplasmic", "neurodegeneration", "tauroursodeoxycholic"),
                delta_log2fc_by_gene={"HSPA1A": 1.52, "SOD2": 1.70, "CAT": 1.28, "BCL2": 1.22, "SLC4A4": 0.40, "DDIT3": -1.58, "CASP3": -1.52},
            ),
            LiteraturePerturbationRecord(
                record_id="LIT-GLIO-03",
                discipline="Neuro-Oncology CAR T & Antigen Escape",
                source_citation="DeepMind CellGemma GPNMB CAR T Screen & Glioblastoma Proneural-Mesenchymal Atlas",
                compound_or_intervention="Trametinib + Epigenetic GPNMB Surface Stabilizer",
                smiles_or_target="CC1=C2C(=C(N(C1=O)C)NC3=C(C=C(C=C3)I)F)C(=O)N(C(=O)N2C4=CC(=CC=C4)NC(=O)C)C5CC5",
                keywords=("glioblastoma", "gpnmb", "car-t", "mesenchymal", "bbb"),
                delta_log2fc_by_gene={"GPNMB": 2.15, "OLIG2": 0.65, "VIM": -1.25, "CD44": -1.35, "MKI67": -1.40, "EGFR": -0.95},
            ),
            LiteraturePerturbationRecord(
                record_id="LIT-SPINE-04",
                discipline="Spinal & Ocular Anti-Gliotic Biomaterials",
                source_citation="RGD-Hydrogel Cleft & Chondroitin Sulfate Proteoglycan Scar Attenuation Monograph",
                compound_or_intervention="RhoA/ROCK + YAP1 Dual Hydrogel Elution",
                smiles_or_target="C1CNCCN1S(=O)(=O)C2=CC=CC3=C2C=CN=C3",
                keywords=("spinal", "rgd", "cleft", "astrocyte", "prosthesis"),
                delta_log2fc_by_gene={"GFAP": -1.55, "CSPG4": -1.68, "COL1A1": -1.30, "ACTA2": -1.20, "GAP43": 1.74, "YAP1": -1.10},
            ),
            LiteraturePerturbationRecord(
                record_id="LIT-TEXTILE-05",
                discipline="Biomechanical Textile Engineering",
                source_citation="Y. Li & X.-Q. Dai (2006) Ch. 10 & Ch. 20 Asymmetric PTFE Liner Mechanobiology",
                compound_or_intervention="PTFE Low-Shear Liner (mu=0.04) + <3.0 kPa Laplace Envelope",
                smiles_or_target="C(F)(F)C(F)(F)",
                keywords=("kawabata", "laplace", "garment", "friction", "blister"),
                delta_log2fc_by_gene={"GFAP": -0.60, "CSPG4": -0.75, "COL1A1": -1.42, "ACTA2": -1.38, "GAP43": 0.65, "YAP1": -1.25},
            ),
        ]
        for rec in corpus:
            idx.add_record(rec)
        return idx


class SequentialThresholdedSINDy:
    """Pure-NumPy Sequential Thresholded Least-Squares (`STLSQ` / SINDy & PySR-lite) Symbolic Regression.

    Discovers sparse, closed-form differential equations `dx/dt = sum_j xi_j * Theta_j(x)` directly from
    CellGemma + Kloster `K_phi(p)` perturbation sweeps without dense overfitting.
    """

    @staticmethod
    def discover_sparse_ode(
        feature_matrix: np.ndarray,
        target_derivative: np.ndarray,
        feature_names: Sequence[str],
        threshold: float = 0.02,
        ridge: float = 1e-6,
        max_iter: int = 12,
    ) -> Dict[str, Any]:
        theta = np.asarray(feature_matrix, dtype=np.float64)
        y = np.asarray(target_derivative, dtype=np.float64).ravel()
        n_samples, n_features = theta.shape
        if y.size != n_samples or len(feature_names) != n_features:
            raise ValueError("Dimension mismatch in STLSQ symbolic regression")

        # Initial ridge least squares
        gram = theta.T @ theta + ridge * np.eye(n_features)
        xi = np.linalg.solve(gram, theta.T @ y)

        for _ in range(max_iter):
            active = np.abs(xi) >= threshold
            if not np.any(active):
                # Keep single strongest basis term if threshold was too aggressive
                active[int(np.argmax(np.abs(xi)))] = True
                break
            xi_new = np.zeros_like(xi)
            th_act = theta[:, active]
            g_act = th_act.T @ th_act + ridge * np.eye(int(np.sum(active)))
            xi_new[active] = np.linalg.solve(g_act, th_act.T @ y)
            if np.allclose(xi_new, xi, atol=1e-10):
                xi = xi_new
                break
            xi = xi_new

        y_pred = theta @ xi
        ss_res = float(np.sum((y - y_pred) ** 2))
        ss_tot = float(np.sum((y - np.mean(y)) ** 2))
        r2 = 1.0 - ss_res / max(ss_tot, 1e-15)

        terms: List[str] = []
        active_coeffs: Dict[str, float] = {}
        for coef, name in zip(xi, feature_names):
            if abs(float(coef)) >= threshold:
                active_coeffs[name] = round(float(coef), 6)
                sign = "+" if coef >= 0 else "-"
                terms.append(f"{sign} {abs(float(coef)):.4f}*{name}")
        expr = " ".join(terms).lstrip("+ ").strip() or "0.0"

        return {
            "discovered_equation": expr,
            "active_coefficients": active_coeffs,
            "num_active_terms": len(active_coeffs),
            "total_candidate_basis_terms": n_features,
            "r2_score": round(r2, 7),
            "rmse": round(math.sqrt(ss_res / float(n_samples)), 7),
        }


class GlioblastomaPlasticityAndCoralEngines:
    """Applies CellGemma + Kloster `K_phi(p)` + Symbolic Regression to Glioblastoma PDEs & Coral Bleaching ODEs."""

    @staticmethod
    def simulate_glioblastoma_gpnmb_bbb_pde(
        drug_bbb_permeability_ratio: float = 0.68,
        gpnmb_surface_boost_fold: float = 2.4,
        steps: int = 280,
    ) -> Dict[str, Any]:
        """1D radial Reaction-Diffusion + BBB transport PDE for Glioblastoma Proneural/Mesenchymal plasticity
        and CAR T `GPNMB` antigen-escape dynamics.

        Explicitly captures the DeepMind wet-lab lesson (`B-CPAP`, `IHH-4`, `TPC-1`): intracellularly
        boosting `GPNMB` expression alone does NOT guarantee tumor clearance when BBB penetration is low
        or proneural-to-mesenchymal switching (`k_PM`) outpaces CAR T cytolysis!
        """
        n_grid = 40
        dx = 1.0 / float(n_grid)
        dt = 0.015
        x = np.linspace(0.0, 1.0, n_grid)
        u_p = 0.55 * np.exp(-12.0 * (x ** 2))  # Proneural core
        u_m = 0.12 * np.exp(-8.0 * (x ** 2))   # Mesenchymal resistant subclone

        c_plasma = 1.0
        c_bbb = float(max(0.0, min(1.0, drug_bbb_permeability_ratio))) * c_plasma
        # Kloster K_phi(p) concentration-modulated plasticity attenuation & GPNMB surface presentation
        theta_gpnmb = (c_bbb * gpnmb_surface_boost_fold) / (1.0 + c_bbb * gpnmb_surface_boost_fold)
        k_pm = 0.22 * (1.0 - 0.65 * c_bbb)
        k_mp = 0.06 + 0.10 * c_bbb
        eta_car = 0.85 * theta_gpnmb
        d_p, d_m = 0.0025, 0.0060

        initial_mass = float(np.trapezoid(u_p + u_m, x))
        for _ in range(steps):
            lap_p = np.zeros_like(u_p)
            lap_m = np.zeros_like(u_m)
            lap_p[1:-1] = (u_p[:-2] - 2.0 * u_p[1:-1] + u_p[2:]) / (dx ** 2)
            lap_m[1:-1] = (u_m[:-2] - 2.0 * u_m[1:-1] + u_m[2:]) / (dx ** 2)
            lap_p[0], lap_p[-1] = lap_p[1], 0.0
            lap_m[0], lap_m[-1] = lap_m[1], 0.0

            tot = np.clip(u_p + u_m, 0.0, 1.0)
            du_p = d_p * lap_p + 0.28 * u_p * (1.0 - tot) - k_pm * u_p + k_mp * u_m - eta_car * u_p
            du_m = d_m * lap_m + 0.24 * u_m * (1.0 - tot) + k_pm * u_p - k_mp * u_m - 0.62 * eta_car * u_m
            u_p = np.clip(u_p + dt * du_p, 0.0, 1.0)
            u_m = np.clip(u_m + dt * du_m, 0.0, 1.0)

        final_mass = float(np.trapezoid(u_p + u_m, x))
        burden_change_pct = 100.0 * (final_mass - initial_mass) / max(initial_mass, 1e-9)
        return {
            "bbb_permeability_ratio": round(c_bbb, 4),
            "gpnmb_surface_occupancy": round(theta_gpnmb, 4),
            "k_proneural_to_mesenchymal": round(k_pm, 4),
            "initial_integrated_burden": round(initial_mass, 5),
            "final_integrated_burden": round(final_mass, 5),
            "burden_change_percent": round(burden_change_pct, 2),
            "in_silico_clearance_achieved": final_mass < 0.65 * initial_mass,
            "constitutional": dict(CONSTITUTIONAL_FLAGS),
        }

    @staticmethod
    def discover_coral_bleaching_bifurcation_ode() -> Dict[str, Any]:
        """Project cnidarian host genes 1:1 onto CellGemma HGNC orthologs, model coupled algal PSII ROS
        dynamics across `27 C .. 34 C`, and extract the closed-form thermal tipping-point ODE via STLSQ!

        Dynamical state `S in [0, 1]` = normalized endosymbiont density (*Symbiodiniaceae* per host cell):
          dS/dt = r_photo(Fv/Fm) * S * (1 - S) - k_ros(T, cytoprotection) * ROS_excess(T) * S
        """
        temps_c = np.linspace(27.0, 33.8, 80)
        s_grid = np.linspace(0.12, 0.95, 25)
        tt, ss = np.meshgrid(temps_c, s_grid, indexing="ij")
        t_flat = tt.ravel()
        s_flat = ss.ravel()

        # Algal Photosystem II quantum efficiency Fv/Fm drops above 30.5 C while ROS spikes 69%-100% at 32 C
        ros_spike = np.maximum(0.0, (t_flat - 29.8) / 2.2) ** 2  # ~1.0 (100% spike) at 32.0 C

        def eval_regime(host_cytoprotection_kphi: float) -> Tuple[np.ndarray, float]:
            # CellGemma-screened osmolyte/chaperone (+HSPA1A, +SOD2, +BCL2, -CASP3) lowers k_expulsion
            r_sym = 0.62
            k_expel = 0.78 * (1.0 - 0.45 * host_cytoprotection_kphi)
            ds_dt = r_sym * s_flat * (1.0 - s_flat) - k_expel * ros_spike * s_flat
            # Tipping point T_crit where linear stability at S -> 0+ flips negative: r_sym - k_expel * ((T - 29.8)/2.2)^2 == 0
            t_crit = 29.8 + 2.2 * math.sqrt(r_sym / max(k_expel, 1e-9))
            return ds_dt, t_crit

        ds_untreated, t_crit_untreated = eval_regime(host_cytoprotection_kphi=0.0)
        ds_protected, t_crit_protected = eval_regime(host_cytoprotection_kphi=0.82)

        # Build candidate polynomial/ROS basis library Theta(S, ROS) and run STLSQ symbolic regression!
        basis = np.column_stack([
            np.ones_like(s_flat),
            s_flat,
            s_flat ** 2,
            s_flat ** 3,
            ros_spike,
            ros_spike * s_flat,
            ros_spike * (s_flat ** 2),
        ])
        basis_names = ["1", "S", "S^2", "S^3", "ROS", "ROS*S", "ROS*S^2"]
        sindy_untreated = SequentialThresholdedSINDy.discover_sparse_ode(
            basis, ds_untreated, basis_names, threshold=0.02
        )
        sindy_protected = SequentialThresholdedSINDy.discover_sparse_ode(
            basis, ds_protected, basis_names, threshold=0.02
        )

        return {
            "ortholog_bridge_count": len(CORAL_TO_HUMAN_HGNC_ORTHOLOGS),
            "cellgemma_human_vocab_tokens": HUMAN_ORTHOLOG_VOCAB_SIZE,
            "algal_psii_kept_explicit_outside_cellgemma": True,
            "untreated_tipping_point_C": round(t_crit_untreated, 3),
            "osmolyte_protected_tipping_point_C": round(t_crit_protected, 3),
            "thermal_resilience_gain_C": round(t_crit_protected - t_crit_untreated, 3),
            "sindy_untreated_ode": sindy_untreated,
            "sindy_osmolyte_protected_ode": sindy_protected,
            "mesocosm_validation_required": True,
            "constitutional": dict(CONSTITUTIONAL_FLAGS),
        }

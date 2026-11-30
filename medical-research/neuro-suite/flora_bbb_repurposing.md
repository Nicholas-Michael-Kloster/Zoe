# Flora Build #6: Live FDA-Approved BBB Drug-Repurposing Bioactivity Report

**Retrieved (UTC):** 2026-11-27T22:04:08Z  
**Filters:** FDA Phase 4 Small Molecules | Wager `CNS-MPO >= 4.0` | Real Wet-Lab `IC50/Ki/Kd <= 500.0 nM`  
**Pool Screened:** `1568` FDA-approved BBB-penetrant drugs across `9` human neuro-oncology & dural-pain targets  
**Verified Wet-Lab Hits:** `12` unique `(drug, target)` nanomolar pairs  
**Boundary:** Open computational pharmacology discovery from published EBI ChEMBL assays & NIH ClinicalTrials.gov v2 (NOT medical advice or clinical treatment recommendation).

## Top Verified Phase 4 BBB-Penetrant Hits (Ranked by Median Wet-Lab Potency)

| Drug | Target | Median nM (Assays) | CNS-MPO | MW / TPSA | Oral | Brain-Tumor Clinical Trial Status | ChEMBL Ref |
| :--- | :--- | ---: | ---: | :--- | :--- | :--- | :--- |
| **FRUQUINTINIB** | `KDR` | **0.35 nM** (3) | **4.05** | 393 / 95.7 | Yes | OVERLOOKED_REPURPOSING_CANDIDATE | `CHEMBL4303214` |
| **REPOTRECTINIB** | `PTK2` | **6.96 nM** (1) | **5.22** | 355 / 80.5 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT04094610, NCT06315010) | `CHEMBL4298138` |
| **CAPSAICIN** | `TRPV1` | **8.0 nM** (6) | **4.21** | 305 / 58.6 | No | OVERLOOKED_REPURPOSING_CANDIDATE | `CHEMBL294199` |
| **ERLOTINIB** | `EGFR` | **11.0 nM** (211) | **4.68** | 393 / 74.7 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT00268684, NCT04193007) | `CHEMBL553` |
| **VORINOSTAT** | `EGFR` | **12.0 nM** (1) | **4.93** | 264 / 78.4 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT00555399, NCT00838929) | `CHEMBL98` |
| **LORLATINIB** | `PTK2` | **17.0 nM** (2) | **4.43** | 406 / 110.1 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT06410040, NCT04634110) | `CHEMBL3286830` |
| **SUNITINIB** | `KDR` | **23.8 nM** (70) | **4.06** | 398 / 77.2 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT00570908, NCT00864864) | `CHEMBL535` |
| **ERLOTINIB HYDROCHLORIDE** | `EGFR` | **42.5 nM** (4) | **4.42** | 430 / 74.7 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT00268684, NCT04193007) | `CHEMBL1079742` |
| **ERLOTINIB** | `KDR` | **124.7 nM** (6) | **4.68** | 393 / 74.7 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT00268684, NCT04193007) | `CHEMBL553` |
| **SUNITINIB** | `EGFR` | **172.1 nM** (6) | **4.06** | 398 / 77.2 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT00570908, NCT00864864) | `CHEMBL535` |
| **LORLATINIB** | `EGFR` | **187.5 nM** (2) | **4.43** | 406 / 110.1 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT06410040, NCT04634110) | `CHEMBL3286830` |
| **SUNITINIB** | `PTK2` | **440.0 nM** (3) | **4.06** | 398 / 77.2 | Yes | VALIDATED_IN_BRAIN_TRIALS (NCT00570908, NCT00864864) | `CHEMBL535` |

## Highlighted Overlooked BBB-Penetrant Repurposing Candidates (`0` Brain Tumor Trials Found)

- **FRUQUINTINIB (`CHEMBL4303214`) -> `KDR` (VEGFR2 (peritumoral cerebral edema & tumor angiogenesis)):** Median **0.35 nM** (best `0.35 nM` across `3` ChEMBL assays `CHEMBL5512977, CHEMBL5524033`), Wager **CNS-MPO `4.05`** (MW `393.4`, TPSA `95.7`, first approved `2023`).
- **CAPSAICIN (`CHEMBL294199`) -> `TRPV1` (TRPV1 (meningeal / dural trigeminal pain nociceptor)):** Median **8.0 nM** (best `6.0 nM` across `6` ChEMBL assays `CHEMBL1293060, CHEMBL3398874`), Wager **CNS-MPO `4.21`** (MW `305.4`, TPSA `58.6`, first approved `2009`).

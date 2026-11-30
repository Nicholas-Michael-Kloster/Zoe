# FDA Drug-Interaction, CYP450 & BBB Safety Audit Sheet

**Retrieved (UTC):** 2026-11-27T21:34:43Z  
**Regimen Checked:** vorasidenib, dexamethasone, rimegepant, carbamazepine, sumatriptan  
**Boundary:** Open computational pharmacology check from official FDA labels. NOT medical advice. Confirm every flag with a licensed pharmacist or neuro-oncologist before changing any medication.

## 1. Drug Profiles & Blood-Brain-Barrier Penetration (Live FDA + EBI ChEMBL)

| Drug | FDA Label Effective | Boxed Warning | CNS-MPO (BBB) | CYP / Transporter Signals Found in FDA Label |
| :--- | :--- | :--- | ---: | :--- |
| **vorasidenib** | 20260620 | no | 3.45 | inducer: CYP2C19, CYP2C9, CYP3A, UGT; inhibitor: BCRP; substrate: BCRP, CYP1A2, CYP2C19, CYP2C9, CYP2D6, CYP3A, P-gp |
| **dexamethasone** | 20251029 | no | 4.77 | none extracted |
| **rimegepant** | 20260424 | no | 1.78 | inducer: CYP3A, CYP3A4; inhibitor: CYP3A, CYP3A4; substrate: BCRP, CYP2C9, CYP3A, CYP3A4, P-gp |
| **carbamazepine** | 20250218 | YES | 4.94 | inducer: CYP1A2; substrate: CYP3A4 |
| **sumatriptan** | 20240928 | no | 5.5 | none extracted |

## 2. Pairwise Interaction & Enzyme Clash Flags

### vorasidenib + rimegepant (`HIGH_REVIEW`)
- Enzyme/Transporter overlap (CYP2C9, CYP3A): vorasidenib label cites inducer activity and rimegepant label cites substrate pathway (may DECREASE blood/brain exposure of rimegepant).
- Enzyme/Transporter overlap (BCRP): vorasidenib label cites inhibitor activity and rimegepant label cites substrate pathway (may INCREASE exposure/toxicity of rimegepant).
- Enzyme/Transporter overlap (CYP3A): rimegepant label cites inducer activity and vorasidenib label cites substrate pathway (may DECREASE blood/brain exposure of vorasidenib).
- Enzyme/Transporter overlap (CYP3A): rimegepant label cites inhibitor activity and vorasidenib label cites substrate pathway (may INCREASE exposure/toxicity of vorasidenib).

### vorasidenib + carbamazepine (`HIGH_REVIEW`)
- FDA label for carbamazepine mentions 'cyp1a2' (relevant to vorasidenib): "...ns Carbamazepine is a potent inducer of hepatic 3A4 and is also known to be an inducer of CYP1A2, 2B6, 2C8/9/19 and may therefore reduce plasma concentrations of co-medications mainly metabolized by CYP 1A2, 2B6, 2C8/9/19 and 3A4, through induction of their metabolism. When u..."
- Enzyme/Transporter overlap (CYP1A2): carbamazepine label cites inducer activity and vorasidenib label cites substrate pathway (may DECREASE blood/brain exposure of vorasidenib).

### dexamethasone + carbamazepine (`MODERATE_REVIEW`)
- FDA label for dexamethasone mentions 'carbamazepine' (relevant to carbamazepine): "...hich induce cytochrome P450 3A4 (CYP 3A4) enzyme activity (e.g., barbiturates, phenytoin, carbamazepine, rifampin) may enhance the metabolism of corticosteroids and require that the dosage of the corticosteroid be increased. Drugs which inhibit CYP 3A4 (e.g., ketoconazole, macrolide..."
- FDA label for carbamazepine mentions 'dexamethasone' (relevant to dexamethasone): "...phone, bupropion, citalopram, clonazepam, clozapine, corticosteroids (e.g., prednisolone, dexamethasone), cyclosporine, dicumarol, dihydropyridine calcium channel blockers (e.g., felodipine), doxycycline, ethosuximide, everolimus, haloperidol, imatinib, itraconazole, lamotrigine, le..."

### rimegepant + carbamazepine (`HIGH_REVIEW`)
- Enzyme/Transporter overlap (CYP3A4): rimegepant label cites inducer activity and carbamazepine label cites substrate pathway (may DECREASE blood/brain exposure of carbamazepine).
- Enzyme/Transporter overlap (CYP3A4): rimegepant label cites inhibitor activity and carbamazepine label cites substrate pathway (may INCREASE exposure/toxicity of carbamazepine).

## 3. Regimen-Wide Safety & Seizure-Threshold Signals (Verbatim FDA Warnings)

- **Seizure / Convulsion Risk [MULTI-DRUG OVERLAP]:** carbamazepine, sumatriptan
- **Hepatotoxicity / Liver Enzymes:** vorasidenib
- **Serotonin Syndrome:** sumatriptan

## 4. FDA Label Citations (`set_id`)

- **vorasidenib:** FDA OpenFDA `set_id=31405fee-55b7-4857-987e-2724ee76be84` (effective `20260620`, brands: VORANIGO)
- **dexamethasone:** FDA OpenFDA `set_id=01cfaa3e-5e30-18fa-e063-6394a90a084e` (effective `20251029`, brands: Dexamethasone)
- **rimegepant:** FDA OpenFDA `set_id=86ef19d2-d6dc-4ac1-a793-dc549cc6bb9b` (effective `20260424`, brands: NURTEC ODT)
- **carbamazepine:** FDA OpenFDA `set_id=047bc284-060a-4db9-bf37-75d10f95a0a6` (effective `20250218`, brands: Carbamazepine)
- **sumatriptan:** FDA OpenFDA `set_id=01293e09-d49a-411d-9647-6f23318ac201` (effective `20240928`, brands: Sumatriptan)

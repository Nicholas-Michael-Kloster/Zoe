# Open-Access MRI Verification Cache (`fixtures/mri_cache/`)

## Non-Clinical Framing
Open computational biomedical research and personal workflow tooling only (`advisory_only=True`, `clinical_action_authorized=False`, `sentience_claimed=False`). NOT medical advice, clinical diagnosis, or treatment recommendation. Always verify findings with a qualified physician, neuro-oncologist, neurologist, or licensed pharmacist.

## Supported Public Open-Access Datasets

`neuro-suite mri-diff --fetch-public <dataset>` downloads and caches real public de-identified / open-access MRI volumes into this directory (or a custom `--cache-dir`) before running strictly local, zero-cloud 3D longitudinal diff and plain-English translation:

1. **`niivue-t1-gd`**
   - Source: NiiVue Demo Images (`https://niivue.github.io/niivue-demo-images/`)
   - Baseline: `register/MNI152_T1_2mm.nii.gz` (MNI152 T1 template, 2mm isotropic)
   - Follow-up: `MR_Gd.nii.gz` (gadolinium-enhanced T1 MRI demonstration volume)
   - License & Attribution: BSD-2-Clause (NiiVue / Chris Rorden) & McConnell Brain Imaging Centre MNI152 template

2. **`niivue-t1-t2`**
   - Source: NiiVue Demo Images (`https://niivue.github.io/niivue-demo-images/`)
   - Baseline: `chris_t1.nii.gz` (structural T1-weighted brain MRI)
   - Follow-up: `chris_t2.nii.gz` (structural T2-weighted brain MRI)
   - License & Attribution: BSD-2-Clause (NiiVue / Chris Rorden open-access structural MRI)

3. **`tcia-upenn-gbm`**
   - Source: The Cancer Imaging Archive (TCIA) NBIA REST API (`https://services.cancerimagingarchive.net/nbia-api/services/v1/`), Collection `UPENN-GBM`
   - Default Longitudinal Pair: `UPENN-GBM-00042` (`t2_Flair_axial`, baseline & follow-up scan dates, 60 DICOM slices per series)
   - License & Attribution: Creative Commons Attribution 4.0 International (CC BY 4.0); Bakas S. et al., TCIA UPENN-GBM Collection

## Zero-Cloud Guarantee
When `--baseline` and `--followup` are supplied directly (or once datasets are cached locally), `mri-diff` performs zero network calls. All NIfTI-1 and uncompressed DICOM parsing, `scipy.ndimage.zoom` resampling, robust MAD z-score segmentation, 3-plane PNG rendering, and plain-English glossary translation execute 100% locally.

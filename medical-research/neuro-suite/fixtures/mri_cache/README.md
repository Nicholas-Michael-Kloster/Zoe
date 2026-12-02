# Open-Access MRI Verification Cache

## Non-Clinical Framing
Open computational biomedical research and personal workflow tooling only (advisory_only=True, clinical_action_authorized=False). NOT medical advice, clinical diagnosis, or treatment recommendation. Always verify findings with a qualified physician, neuro-oncologist, neurologist, or licensed pharmacist.

## Public Open-Access Datasets Supported by `neuro-suite mri-diff --fetch-public`

1. **`niivue-t1-gd`**
   - Source: NiiVue Demo Images (`https://niivue.github.io/niivue-demo-images/`)
   - Baseline: `register/MNI152_T1_2mm.nii.gz` (MNI152 T1 template, 2mm isotropic)
   - Follow-up: `MR_Gd.nii.gz` (gadolinium-enhanced T1 MRI demonstration volume)
   - License / Attribution: BSD-2-Clause (NiiVue / Chris Rorden) & McConnell Brain Imaging Centre MNI152 template

2. **`niivue-t1-t2`**
   - Source: NiiVue Demo Images (`https://niivue.github.io/niivue-demo-images/`)
   - Baseline: `chris_t1.nii.gz` (T1-weighted brain MRI)
   - Follow-up: `chris_t2.nii.gz` (T2-weighted brain MRI)
   - License / Attribution: BSD-2-Clause (NiiVue / Chris Rorden open-access structural MRI)

3. **`tcia-upenn-gbm`**
   - Source: The Cancer Imaging Archive (TCIA) NBIA REST API (`https://services.cancerimagingarchive.net/nbia-api/services/v1/`), Collection `UPENN-GBM`
   - Example Longitudinal Pair: `UPENN-GBM-00042` (`t2_Flair_axial`, two distinct scan dates)
   - License / Attribution: Creative Commons Attribution 4.0 International (CC BY 4.0); Bakas S. et al., TCIA UPENN-GBM Collection

## Zero-Cloud Guarantee
Once downloaded into this cache directory (or when local `--baseline` and `--followup` paths are provided directly), all 3D MRI reading, resampling, z-score diff computation, PNG rendering, and plain-English report translation execute 100% locally with zero network calls.

# PrintTrace AI — Phase 2 Dataset Audit Report

**Target Architecture:** PyTorch MobileNetV3 Transfer Learning (6-Class Textile Printing Defect Classifier)  
**Target Directory:** `ai-service/datasets/textile_defects/`  
**Target Classes:**
1. `cracking`
2. `bleeding`
3. `fading`
4. `pinholes`
5. `uneven_coverage`
6. `normal`

---

## 1. Candidate Public Dataset Evaluation

| Dataset | Source / DOI | Licence | Total Images & Format | Original Classes | Annotations | Visual Match to 6 Textile-Printing Classes | Decision |
|---|---|---|---|---|---|---|---|
| **FabricSpotDefect** | Mendeley Data (`10.17632/6574nhzm8x.1`; v2 CottonFabricImageBD `10.17632/3vc56ddjhw`) | **CC BY 4.0** | 1,014 raw RGB `.jpg` images (5,614 `.jpg` incl. Roboflow augmentations; v2 has 28,606 files incl. `augmented_*.jpg`) | Spot anomalies: stains, discolorations, oil marks, rust, blood marks across cotton, linen, silk, denim, patterned fabric | COCO JSON & YOLO bounding boxes / polygons | **No reliable class match.** Oil/rust/blood stains on raw/everyday fabric are not chemical ink `bleeding`, `cracking`, `fading`, `pinholes`, or `uneven_coverage`. Also contains heavy pre-augmented duplicates (`augmented_*.jpg`) risking data leakage, and direct `public-files` links returned HTTP `403` to automated download. | **Rejected for direct mapping** |
| **FabriD** | Mendeley Data (`10.17632/vncdwps24r.5`) | **CC BY 4.0** | 3,166 unique RGB `.jpg` images (6,332 `.jpg` in repo including `*_result.jpg` visualization renders) | `Needle Mark` (581), `Hole` (582), `Stains` (565), `Missing Yarn` (719), `Defect-free` (802) | Roboflow YOLO `.txt`, class labels, polygon masks | **No match to 5 printing defect classes.** `Needle Mark` and `Missing Yarn` are mechanical knitting/weaving flaws; `Hole` is torn substrate fabric (not ink micro-pinholes); `Stains` are general surface dirt/stains (not print ink bleeding). Mapping `Defect-free` (unprinted/general fabric) to `normal` while printing defects appear on printed graphics would introduce severe domain/background bias. | **Rejected for direct mapping** |
| **AITEX Fabric Image Database (AFID)** | AITEX (`aitex.es/afid/` / Silvestre-Blanes et al., AUTEX 2019; GitHub mirrors) | **Academic / Non-Commercial Citation** | 245 `.png` images (`4096 × 256` grayscale/monochrome loom strips) | `000` Defect-free (140); 12 loom weaving defect codes (105): `01 Broken end`, `02 Broken yarn`, `10 Broken pick`, `16 Weft curling`, `19 Fuzzyball`, `22 Cut selvage`, `23 Crease`, `25 Warp ball`, `27 Knots`, `29 Contamination`, `30 Nep`, `36 Weft crack` | Binary pixel masks (`_mask.png`) | **No match.** All 12 defect codes are raw loom weaving faults (`36 Weft crack` is a missing/broken weft thread gap, not cured ink cracking). Extreme `4096 × 256` panoramic grayscale aspect ratio is incompatible with RGB garment print classification. | **Rejected** |
| **FabricEyes-ACD** | Fudan University (`ICME 2026`) | **Not yet publicly released** | Reference-based anomaly change detection pairs | Reference-pair textile anomaly detection | Change masks | **Unavailable.** Public archive and explicit open licence (`MIT` / `CC BY`) are not publicly accessible as of inspection. | **Unavailable** |
| **LUSITANOv2** *(Checked additionally)* | Zenodo (`Paulo de Oliveira, S.A.`) | **CC BY 4.0** | 25,120 RGB line-scan `.png`/image strips (`4096 × 1024`) | Single class-agnostic label: `"defect"` (12,654 defective, 12,466 defect-free) | 18,557 YOLO bounding boxes (`"defect"`) | **No sub-class labels.** Does not distinguish printing defects (`cracking`, `bleeding`, `fading`, `pinholes`, `uneven_coverage`). | **Rejected** |
| **Roboflow "Fabric Print Defect"** *(Checked additionally)* | Roboflow Universe | **CC BY 4.0** | ~91 images | Print registration/element classes (`Centre logo`, `Red Pallete`, `White Pallete`) | Object detection boxes | **No match.** Annotates logo/palette regions rather than the 5 printing failure types. | **Rejected** |

---

## 2. Prepared Directory Audit (`ai-service/datasets/textile_defects/`)

| Target Class | Prepared Directory | Image Count | Format / Resolution | Annotations | Status |
|---|---|---:|---|---|---|
| **Cracking** | `ai-service/datasets/textile_defects/cracking/` | `0` | N/A | None | **MISSING** |
| **Bleeding** | `ai-service/datasets/textile_defects/bleeding/` | `0` | N/A | None | **MISSING** |
| **Fading** | `ai-service/datasets/textile_defects/fading/` | `0` | N/A | None | **MISSING** |
| **Pinholes** | `ai-service/datasets/textile_defects/pinholes/` | `0` | N/A | None | **MISSING** |
| **Uneven Coverage** | `ai-service/datasets/textile_defects/uneven_coverage/` | `0` | N/A | None | **MISSING** |
| **Normal** | `ai-service/datasets/textile_defects/normal/` | `0` | N/A | None | **MISSING** |

- **Total Genuine Training Images:** `0`
- **Downloaded Datasets:** `0` (no public dataset had valid class correspondence to textile printing failures)
- **Duplicate / Data Leakage Check (`audit_dataset.py`):** Implemented SHA-256 exact-hash and 64-bit `dHash` perceptual-hash verification (`0` duplicates currently present; also flagged that `FabricSpotDefect` and `FabriD` distribute pre-augmented and `*_result.jpg` images that would leak across splits if ingested uncleaned).
- **Suitable for MobileNetV3 Training?** **NO** — Cannot train a genuine 6-class MobileNetV3 textile printing defect model without real labeled images per class.

---

## 3. Data Required to Unblock Phase 3 (MobileNetV3 Training)

To train a genuine, non-fabricated **MobileNetV3** classifier with reliable validation and test metrics:
1. **Minimum Recommended Dataset Size:** At least **150–300 raw, un-augmented RGB images per class** (900–1,800+ total images across all 6 classes), captured from real printed T-shirts / garments / printed fabric swatches under factory or inspection-booth lighting.
2. **Recommended Split & Leakage Prevention:**
   - **70% Train / 15% Validation / 15% Test**, split **at the source garment / batch level** before any data augmentation (so photos of the same garment or cropped tiles never appear in both Train and Validation/Test).
   - Run `ai-service/.venv/Scripts/python.exe ai-service/scripts/audit_dataset.py` after placing images into the 6 folders to verify zero duplicates and balanced counts.
3. **Collection Options:**
   - Capture real printed textile samples directly from your printing unit (screen printing / DTG / rotary print test swatches intentionally cured at varied temperatures, pressures, and ink viscosities) and place them into the 6 prepared folders.
   - Or supply a private/licensed printed-textile defect dataset archive into `ai-service/datasets/raw/`.

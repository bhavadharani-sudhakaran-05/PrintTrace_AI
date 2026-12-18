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

---

## 4. Phase 6B / 6C – Expanded Online & GPD Dataset Audit (`Option A – Strict Clean Hygiene`)

**Decision Applied:** **Option A – Strict Clean Hygiene.** No GPD or third-party datasets were downloaded or imported into `ai-service/datasets/textile_defects/`. All 6 target folders remain at **`0`** images.

### 4.1 Primary Evaluation: Garment Printing Defects (`JiaoKM/GPD_dataset`)

- **Repository & Publication:** [`JiaoKM/GPD_dataset`](https://github.com/JiaoKM/GPD_dataset) (PRCV 2024, Springer LNCS; DOI `10.1007/978-981-97-8493-6_21`).
- **Licence & Legal Caveats:** **GNU GPL-3.0** copyleft licence; factory photos also display third-party registered trademarks (`adidas`, `PUMA`, `LI-NING`, `THE NORTH FACE`).
- **Verified Counts (Full Git Tree Audit):**
  - **4,039 RGB `.jpg` classification images** (`1,508 train/good` [README states 1,510], `869 test/good`, `1,662 test` defective across 8 classes: `color=200`, `dim=217`, `hole=222`, `letter=120`, `miss=220`, `over=226`, `scratch=241`, `stain=216`) + **1,662** binary `ground_truth` masks (`714 .jpg` + `948 .png`), spanning `600×600` px to `2857×2856` px across **36 product folders (`p001`–`p036`)**.
- **Forensic & Visual Findings:**
  1. **17 Online Products (`p001–p004, p006–p016, p018, p020`):** `1,428 good` + `714` defects. Visual inspection shows **16/17 (`1,344 good` + `672` defects)** are **flat 2D digital vector graphics** with zero textile weave (only `p016` shows real dark knit folds), with heavy near-duplication per design (`p001/good`: `2,874/3,486` pairs within `dHash <= 5`).
  2. **19 Factory Products (`p005, p017, p019, p021–p036`):** `949 good` (`794 train + 155 test`) are genuine inspection-camera photographs of 19 real printed T-shirts (`0/19` sampled had Photoshop headers, though repeated shots per shirt yield `161/1,225` `dHash <= 5` pairs in `p005`).
  3. **All 8 Defect Categories (`1,662` images) Are Photoshop-Edited:** **36/36** sampled defect files (1 per product) contain Adobe Photoshop APP13/APP14/XMP metadata (`Adobe Photoshop 21.0` / `CC 2019`, saved days after camera capture), `1,014` defect filenames overlap directly with `good` filenames (`p005/test/good/Image_20230904132524999.jpg` vs `p005/test/over/Image_20230904132524999.jpg` is **99.87% pixel-identical** aside from a pasted inverted `'d'`), and visual GT crops show localized digital brushes, splatter stamps, Gaussian blur rectangles, erased characters, and cutout patches rather than natural chemical/mechanical printing failures (`cracking`, `bleeding`, `fading`, `pinholes`, `uneven_coverage`).
- **Decision (Option A):** **Entire `GPD_dataset` Rejected (`0` images imported)** — defects are digitally simulated, online designs are largely flat graphics, and `GPL-3.0` + brand logos conflict with clean commercial hygiene.

### 4.2 Phase 6C – Expanded Public Dataset Search & Evaluation

| Candidate Dataset / Source | Platform / Licence | Verified Scope & Format | Real Printed-Fabric Photos? | Match to 6 PrintTrace Classes | Usable Count | Decision |
|---|---|---|---|---|---|---|
| **`DPFD-DET`** *(AdaptiveDet / Zebin Su et al., J. Nat. Fibers 2025)* | **Author-held / Private** *(no verified public download URL; licence unlisted)* | 8 digital textile printing classes (`PASS track`, `PASS tracks`, `ink leakage`, `blank`, `ghost`, `fluff`, `water leakage`, `pulp`) | **Yes** *(digital inkjet textile prints)* | Closest match (`ink leakage` / `pulp` / `ghost` / `blank`), but publicly inaccessible & non-matching class split | **0** *(Unavailable)* | **Unavailable** *(Author request only)* |
| **Tianchi Fabric Defect** *(Alibaba Cloud 2019 Guangdong Competition & YOLO mirrors)* | Competition portal / Mirrors (**CC BY 4.0** / **CC BY-NC-SA 4.0**; verify original terms) | **20–22 classes** (`broken_ends`, `hole`, `knots`, `dead_folds`, `stain`, `color_shading`, etc.); high-res roll crops | Primarily solid dyed/woven mill rolls *(some patterned subsets)* | Predominantly loom/finishing faults; `color_shading`/`stain` lack garment screen/DTG defect fidelity | **0** | **Rejected** |
| **`ZJU-Leaper`** *(Zhejiang Univ., IEEE TAI 2020)* | Academic portal (`qaas.zju.edu.cn`, **Academic / Non-Commercial**) | 19 patterns (`Group 4`: `Floral Print 1–3`); binary **`Normal` vs `Defective`** + pixel masks/boxes | **Yes** *(Groups 4–5)* | **No defect sub-class labels** (`cracking`/`bleeding`/`fading`/`pinholes`/`uneven_coverage` absent) | **0** | **Rejected** |
| **`BDFD9`** *(Nath et al., Mendeley Data)* | Mendeley (**CC BY 4.0**) | **1,088** factory images; 9 classes (`DropStitch`, `Hole`, `LineMark`, `Knot`, `Oil Spot`, `Setup`, `Slub`, `Yarn Dust`); YOLOv8 boxes/masks | No *(raw knit/woven fabrics)* | 100% knitting/weaving faults | **0** | **Rejected** |
| **`RAW-FABRID`** *(Pérez-Llorens et al., Mendeley Data)* | Mendeley (**CC BY 4.0**) | **709 grayscale** (`1792×1024`) line-scan images + `256×256` patches, COCO JSON & binary masks | No *(raw unprinted cloth)* | Grayscale loom/weaving anomaly masks only | **0** | **Rejected** |
| **`ZD001_FD`** *(Zhejiang Sci-Tech, Mendeley Data)* | Mendeley (**CC BY 4.0**) | 8 weaving classes (`Broken end`, `Misdraw`, `Reediness`, `Thin/Thick place`, `Hole`, `Cotton ball`, `Kinky filling`) | No *(raw grey cloth)* | 100% loom weaving defects | **0** | **Rejected** |
| **`Fabric Defects Object Detection`** *(Neamah, Figshare 2024)* | Figshare (**CC BY 4.0**) | **720** RGB images (~180/class): `Oil`, `Hole`, `Cutting`, `Crack` (YOLO + `.mat`) | Colored/mixed textiles *(unverified print provenance)* | `Oil`/`Hole`/`Cutting` are non-print faults; `Crack` denotes torn fabric rather than cured ink fissures | **0** | **Rejected** |
| **`Fabric Defects Dataset`** *(Saleem, Mendeley `663j22s43c`)* | Mendeley (**CC BY 4.0**) | **2,739** images: `Defect-free` (1,666), `Hole` (281), `Stain` (398), `Lines`/`Horizontal`/`Vertical` (394) | Primarily plain/woven compilations | Weaving lines/holes + general fabric stains | **0** | **Rejected** |
| **`Fab-IL`** *(Cai et al., Zenodo)* | Zenodo (**Open repository; verify exact licence inside archive**) | **97,575 RGB** images across 4 textile factories, 16 defect classes + 1 normal | Multi-factory textile surfaces *(classes unprinted in abstract)* | Built for industrial mill continual learning; no public evidence of textile-printing failure classes | **0** | **Excluded / Unverified** |
| **`IVD-SEG / Fabric-SEG`** *(Zenodo)* | Zenodo (**Apache-2.0**) | `5,686` standardized `256×256` images across 12 datasets; binary/semantic masks | Compiled surface textures | Generic segmentation masks without the 6 printing defect classes | **0** | **Rejected** |
| **`SimTho/IndustrialTextileDataset`** *(HuggingFace / Drive)* | HuggingFace + Drive (**Licence unspecified**) | ~`5,762` RGB images across 10 camera/fabric types (`train/good`, `test/good`, `test/anomaly`) | Mixed industrial fabrics | Binary anomaly labels only; no defect sub-classes | **0** | **Rejected** |
| **`TILDA` (`C3`/`C4`) & `TFD` & `belkhirnacim`** | Univ. Freiburg / Kaggle (**Academic** / **CC BY-NC-SA 4.0**) | `TILDA`: `3,200` grayscale `768×512` (`C3` = 400 printed); `TFD`: 10 fabrics (~10% artificial flaws); `belkhirnacim`: `32×32`/`64×64` grayscale patches | `TILDA C3` is printed **grayscale** only | Missing RGB color channels (`bleeding`/`fading`), non-printing defect types, or tiny grayscale/artificial patches | **0** | **Rejected** |
| **`BeglarianFabrics/textile-dataset-sample`** *(HuggingFace)* | HF Gated Sample (**CC BY-NC-4.0**) | **486** studio photos of `100` clean fabrics (incl. patterned/printed); zero defects | Yes *(clean fabric references)* | **0 defect classes**; non-commercial evaluation sample only | **0** *(minor `normal` ref only)* | **Excluded for defects** |
| **`Taktpixel2025PD-CD`** *(GitHub / Zenodo)* | GitHub/Zenodo (**CC BY-SA 4.0**) | Offset/inkjet paper print change-detection pairs + pixel masks | **No** *(paper/graphic prints, simulated defects)* | Not textile substrate; synthetic change-detection domain | **0** | **Rejected** |

### 4.3 Verified Missing-Class Summary & Practical Next Strategy

- **Verified Usable Online Images Imported:** `cracking: 0`, `bleeding: 0`, `fading: 0`, `pinholes: 0`, `uneven_coverage: 0`, `normal: 0` (**0 / 600–1,800 required**).
- **Conclusion:** No genuinely labelled, open-licence public dataset currently provides real textile-printing defect photographs matching PrintTrace AI's five defect mechanisms.
- **Most Practical Next Collection Strategy (Zero Synthetic Image Edits, No Factory Visit Required):**
  1. **Controlled Bench-Top Physical Swatch Reproduction:** Create genuine defects on **real printed T-shirts / cotton & polyester swatches** (cheap printed blanks, test transfers, or small DIY screen/fabric-ink prints) and photograph them with a top-down camera (`>= 640×480`, diffuse 5000–6500K lighting, distinct `batch_id` per physical swatch):
     - **`cracking`**: Flex/stretch or over-/under-cure plastisol/screen prints until real ink fissures appear.
     - **`bleeding`**: Over-ink + damp steam/heat press on reactive/water-based/sublimation print borders so genuine capillary dye haloing occurs.
     - **`fading`**: Subject split batches of real printed swatches to UV, high-heat scorch, or harsh wash-fastness cycles next to unwashed controls.
     - **`pinholes`**: Pull solid ink through lint-dusted/partially blocked mesh or air-trapped squeegee passes leaving real `0.2–2 mm` voids in ink.
     - **`uneven_coverage`**: Low/tilted squeegee pressure or starved ink passes producing genuine streaky ink density across the weave.
     - **`normal`**: Clean, defect-free printed swatches/garments across the same substrates and inks.
  2. **Partner Print-Shop Scrap Collection:** Collect defective reject swatches/misprint cut-offs by mail/drop-off from local screen/DTG printers (requires no on-site factory access) and ingest through `acquisition_intake.py` + `review_annotations.py` grouped by garment/swatch `batch_id`.
  3. **Optional Academic Outreach:** Contact the `DPFD-DET` authors (Xi'an Polytechnic Univ.) strictly as a supplementary research-only inquiry if digital-inkjet defect classes (`ink leakage`, `blank`, `pulp`) are desired later — subject to licensing review.


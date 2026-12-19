# Archived ML & Dataset Pipeline Artifacts (Phase 7C)

These files were archived (not deleted) during the Phase 7C Non-ML Architecture Migration after online dataset audits (`ai-service/datasets/DATASET_AUDIT.md`) confirmed that no genuinely labelled public datasets cover PrintTrace AI's five textile-printing failure classes (`cracking`, `bleeding`, `fading`, `pinholes`, `uneven_coverage`).

- `train_mobilenetv3.py`: Legacy 6-class MobileNetV3 transfer-learning script.
- `scripts/`: Dataset validation, deduplication, source tracking, intake, readiness reporting, and annotation review scripts.
- `datasets/`: Empty class directories and CSV templates (`annotations_template.csv`, `sources_template.csv`).
- `tests/`: Unit tests for dataset readiness, acquisition safeguards, and batch-aware manifest splitting.

Active dataset research & collection guides remain preserved in `ai-service/datasets/` (`DATASET_AUDIT.md`, `COLLECTION_GUIDE.md`, `READINESS_REPORT.md`, `READINESS_REPORT.json`).

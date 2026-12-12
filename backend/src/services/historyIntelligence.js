const { db } = require('../db/database');

/**
 * Module 5: Historical Defect Intelligence
 * Compares the current production batch & defect against past records
 * to uncover recurring issues, parameter correlations, and similar historical batches.
 */
function findHistoricalIntelligence(defectType, params, currentInspectionId = null) {
  const sameDefectRows = db
    .prepare(`
      SELECT
        di.id AS inspection_id,
        pb.batch_code,
        pb.ink_type,
        pb.fabric_type,
        pb.temperature_c,
        pb.curing_time_sec,
        pb.printing_pressure_bar,
        di.defect_type,
        di.confidence_pct,
        di.severity,
        di.primary_action,
        di.status,
        di.analyzed_at
      FROM defect_inspections di
      JOIN production_batches pb ON pb.id = di.batch_id
      WHERE di.defect_detected = 1
        AND di.defect_type = ?
        AND (? IS NULL OR di.id != ?)
      ORDER BY di.analyzed_at DESC
      LIMIT 15
    `)
    .all(defectType, currentInspectionId, currentInspectionId);

  const sameComboStats = db
    .prepare(`
      SELECT
        COUNT(*) AS total_combo_batches,
        SUM(CASE WHEN di.defect_detected = 1 THEN 1 ELSE 0 END) AS defect_combo_batches
      FROM defect_inspections di
      JOIN production_batches pb ON pb.id = di.batch_id
      WHERE pb.ink_type = ? AND pb.fabric_type = ?
    `)
    .get(params.ink_type || 'Reactive Ink', params.fabric_type || 'Cotton');

  // Score similarity based on ink, fabric, temperature, curing time, and pressure
  const scoredMatches = sameDefectRows.map((row) => {
    let score = 45; // base match for identical defect class
    if (row.ink_type === params.ink_type) score += 20;
    if (row.fabric_type === params.fabric_type) score += 15;
    const tempDiff = Math.abs(Number(row.temperature_c) - Number(params.temperature_c || 160));
    const timeDiff = Math.abs(Number(row.curing_time_sec) - Number(params.curing_time_sec || 60));
    const pressDiff = Math.abs(Number(row.printing_pressure_bar) - Number(params.printing_pressure_bar || 2.5));
    score += Math.max(0, 10 - tempDiff * 0.5);
    score += Math.max(0, 6 - timeDiff * 0.15);
    score += Math.max(0, 4 - pressDiff * 2);

    return {
      ...row,
      similarityPct: Math.min(99, Math.round(score))
    };
  });

  scoredMatches.sort((a, b) => b.similarityPct - a.similarityPct);

  const recurringAlert =
    sameDefectRows.length >= 2
      ? `Recurring Pattern: ${defectType} has occurred ${sameDefectRows.length} times previously${
          sameComboStats.defect_combo_batches > 1
            ? ` (${sameComboStats.defect_combo_batches} of ${sameComboStats.total_combo_batches} batches using ${params.ink_type} on ${params.fabric_type})`
            : ''
        }.`
      : sameDefectRows.length === 1
      ? `1 prior ${defectType} case found in production history (${sameDefectRows[0].batch_code}).`
      : `First recorded ${defectType} occurrence in current history.`;

  return {
    recurringCount: sameDefectRows.length,
    comboTotal: sameComboStats.total_combo_batches || 0,
    comboDefects: sameComboStats.defect_combo_batches || 0,
    recurringAlert,
    similarBatches: scoredMatches.slice(0, 4)
  };
}

function getRecurringPatterns() {
  const patterns = db
    .prepare(`
      SELECT
        di.defect_type,
        pb.ink_type,
        pb.fabric_type,
        COUNT(*) AS occurrences,
        ROUND(AVG(pb.temperature_c), 1) AS avg_temp_c,
        ROUND(AVG(pb.curing_time_sec), 0) AS avg_curing_sec,
        ROUND(AVG(pb.printing_pressure_bar), 2) AS avg_pressure_bar,
        MAX(di.analyzed_at) AS last_seen
      FROM defect_inspections di
      JOIN production_batches pb ON pb.id = di.batch_id
      WHERE di.defect_detected = 1
      GROUP BY di.defect_type, pb.ink_type, pb.fabric_type
      HAVING COUNT(*) >= 1
      ORDER BY occurrences DESC, last_seen DESC
      LIMIT 8
    `)
    .all();

  return patterns;
}

module.exports = { findHistoricalIntelligence, getRecurringPatterns };

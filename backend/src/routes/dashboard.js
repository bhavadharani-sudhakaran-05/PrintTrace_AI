const express = require('express');
const { db } = require('../db/database');
const { findHistoricalIntelligence } = require('../services/historyIntelligence');

const router = express.Router();

function formatDayLabel(isoDate) {
  const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  return days[new Date(isoDate).getDay()];
}

router.get('/', (req, res) => {
  try {
    const totals = db
      .prepare(`
        SELECT
          COUNT(*) AS totalBatches,
          SUM(CASE WHEN defect_detected = 1 THEN 1 ELSE 0 END) AS defectCount
        FROM defect_inspections
      `)
      .get();

    const totalBatches = totals.totalBatches || 0;
    const defectCount = totals.defectCount || 0;
    const defectRate = totalBatches > 0 ? Number(((defectCount / totalBatches) * 100).toFixed(1)) : 0;
    const qualityScore = Number((100 - defectRate).toFixed(1));

    // Latest inspection (prefer latest analyzed inspection so dashboard updates immediately on new upload)
    const latestRow = db
      .prepare(`
        SELECT
          di.*,
          pb.batch_code,
          pb.operator_name,
          pb.ink_type,
          pb.ink_viscosity,
          pb.fabric_type,
          pb.fabric_gsm,
          pb.temperature_c,
          pb.curing_time_sec,
          pb.printing_pressure_bar,
          pb.mesh_count,
          pb.ambient_humidity_pct,
          pb.print_speed_m_min
        FROM defect_inspections di
        JOIN production_batches pb ON pb.id = di.batch_id
        ORDER BY di.analyzed_at DESC, di.id DESC
        LIMIT 1
      `)
      .get();

    let latestInspection = null;
    if (latestRow) {
      const parsed = {
        ...latestRow,
        defect_detected: Boolean(latestRow.defect_detected),
        cv_metrics: JSON.parse(latestRow.cv_metrics || '{}'),
        possible_root_causes: JSON.parse(latestRow.possible_root_causes || '[]'),
        root_cause_factors: JSON.parse(latestRow.root_cause_factors || '[]'),
        suggested_actions: JSON.parse(latestRow.suggested_actions || '[]')
      };
      parsed.historical = findHistoricalIntelligence(
        parsed.defect_type,
        parsed,
        parsed.id
      );
      latestInspection = parsed;
    }

    // 7-day trend ordered oldest -> newest
    const allRows = db
      .prepare(`
        SELECT analyzed_at, defect_detected
        FROM defect_inspections
        ORDER BY analyzed_at ASC
      `)
      .all();

    const dayBuckets = new Map();
    const now = Date.now();
    for (let i = 6; i >= 0; i--) {
      const d = new Date(now - i * 24 * 60 * 60 * 1000);
      const key = d.toISOString().slice(0, 10);
      dayBuckets.set(key, { label: formatDayLabel(d.toISOString()), total: 0, defects: 0 });
    }

    for (const r of allRows) {
      const key = r.analyzed_at.slice(0, 10);
      if (dayBuckets.has(key)) {
        const b = dayBuckets.get(key);
        b.total++;
        if (r.defect_detected) b.defects++;
      }
    }

    const weeklyTrend = Array.from(dayBuckets.values()).map((b) => ({
      day: b.label,
      defects: b.defects,
      total: b.total,
      qualityPct: b.total > 0 ? Number((((b.total - b.defects) / b.total) * 100).toFixed(1)) : 90
    }));

    const recentActivity = db
      .prepare(`
        SELECT id, inspection_id, event_type, message, created_at
        FROM activity_logs
        ORDER BY created_at DESC, id DESC
        LIMIT 8
      `)
      .all();

    const openAlerts = db
      .prepare(`
        SELECT di.id, pb.batch_code, di.defect_type, di.severity, di.analyzed_at
        FROM defect_inspections di
        JOIN production_batches pb ON pb.id = di.batch_id
        WHERE di.defect_detected = 1 AND di.status != 'Resolved'
        ORDER BY di.analyzed_at DESC
        LIMIT 5
      `)
      .all();

    res.json({
      kpis: {
        totalBatches,
        defectCount,
        defectRate,
        qualityScore,
        defectRateTrend: 'down'
      },
      latestInspection,
      weeklyTrend,
      recentActivity,
      notifications: openAlerts
    });
  } catch (err) {
    console.error('Dashboard error:', err);
    res.status(500).json({ error: 'Failed to load dashboard data' });
  }
});

module.exports = router;

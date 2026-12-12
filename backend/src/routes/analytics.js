const express = require('express');
const { db } = require('../db/database');
const { getRecurringPatterns } = require('../services/historyIntelligence');

const router = express.Router();

router.get('/', (req, res) => {
  try {
    const defectDistribution = db
      .prepare(`
        SELECT defect_type AS type, COUNT(*) AS count
        FROM defect_inspections
        WHERE defect_detected = 1
        GROUP BY defect_type
        ORDER BY count DESC
      `)
      .all();

    const inkPerformance = db
      .prepare(`
        SELECT
          pb.ink_type AS label,
          COUNT(*) AS total,
          SUM(CASE WHEN di.defect_detected = 1 THEN 1 ELSE 0 END) AS defects
        FROM defect_inspections di
        JOIN production_batches pb ON pb.id = di.batch_id
        GROUP BY pb.ink_type
        ORDER BY total DESC
      `)
      .all();

    const fabricPerformance = db
      .prepare(`
        SELECT
          pb.fabric_type AS label,
          COUNT(*) AS total,
          SUM(CASE WHEN di.defect_detected = 1 THEN 1 ELSE 0 END) AS defects
        FROM defect_inspections di
        JOIN production_batches pb ON pb.id = di.batch_id
        GROUP BY pb.fabric_type
        ORDER BY total DESC
      `)
      .all();

    // Aggregate root cause frequencies
    const causeRows = db
      .prepare(`
        SELECT possible_root_causes
        FROM defect_inspections
        WHERE defect_detected = 1
      `)
      .all();

    const causeMap = new Map();
    for (const r of causeRows) {
      const list = JSON.parse(r.possible_root_causes || '[]');
      for (const cause of list) {
        const normalized = cause.replace(/\s*\([^)]*\)/g, '').trim();
        causeMap.set(normalized, (causeMap.get(normalized) || 0) + 1);
      }
    }
    const rootCauseFrequency = Array.from(causeMap.entries())
      .map(([cause, count]) => ({ cause, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 7);

    // 7-day trend
    const allRows = db
      .prepare('SELECT analyzed_at, defect_detected FROM defect_inspections ORDER BY analyzed_at ASC')
      .all();
    const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    const dayBuckets = new Map();
    const now = Date.now();
    for (let i = 6; i >= 0; i--) {
      const d = new Date(now - i * 24 * 60 * 60 * 1000);
      dayBuckets.set(d.toISOString().slice(0, 10), {
        day: days[d.getDay()],
        total: 0,
        defects: 0
      });
    }
    for (const r of allRows) {
      const k = r.analyzed_at.slice(0, 10);
      if (dayBuckets.has(k)) {
        const b = dayBuckets.get(k);
        b.total++;
        if (r.defect_detected) b.defects++;
      }
    }
    const weeklyQualityTrend = Array.from(dayBuckets.values()).map((b) => ({
      day: b.day,
      defects: b.defects,
      total: b.total,
      qualityPct: b.total > 0 ? Number((((b.total - b.defects) / b.total) * 100).toFixed(1)) : 90
    }));

    const recurringPatterns = getRecurringPatterns();

    res.json({
      defectDistribution,
      inkPerformance,
      fabricPerformance,
      rootCauseFrequency,
      weeklyQualityTrend,
      recurringPatterns
    });
  } catch (err) {
    console.error('Analytics error:', err);
    res.status(500).json({ error: 'Failed to load analytics' });
  }
});

module.exports = router;

const express = require('express');
const { db } = require('../db/database');
const { findHistoricalIntelligence } = require('../services/historyIntelligence');

const router = express.Router();

function parseInspectionRow(row) {
  return {
    ...row,
    defect_detected: Boolean(row.defect_detected),
    cv_metrics: JSON.parse(row.cv_metrics || '{}'),
    possible_root_causes: JSON.parse(row.possible_root_causes || '[]'),
    root_cause_factors: JSON.parse(row.root_cause_factors || '[]'),
    suggested_actions: JSON.parse(row.suggested_actions || '[]')
  };
}

router.get('/', (req, res) => {
  try {
    const {
      search = '',
      defectType = 'All',
      status = 'All',
      inkType = 'All',
      onlyDefects = 'false',
      days = 'all',
      limit = '50'
    } = req.query;

    const conditions = [];
    const params = [];

    if (search.trim()) {
      const q = `%${search.trim()}%`;
      conditions.push(`(pb.batch_code LIKE ? OR pb.ink_type LIKE ? OR pb.fabric_type LIKE ? OR di.defect_type LIKE ? OR di.primary_action LIKE ?)`);
      params.push(q, q, q, q, q);
    }
    if (defectType && defectType !== 'All') {
      conditions.push('di.defect_type = ?');
      params.push(defectType);
    }
    if (status && status !== 'All') {
      conditions.push('di.status = ?');
      params.push(status);
    }
    if (inkType && inkType !== 'All') {
      conditions.push('pb.ink_type = ?');
      params.push(inkType);
    }
    if (onlyDefects === 'true') {
      conditions.push('di.defect_detected = 1');
    }
    if (days && days !== 'all') {
      const numDays = Number(days);
      if (Number.isFinite(numDays) && numDays > 0) {
        const cutoffIso = new Date(Date.now() - numDays * 24 * 60 * 60 * 1000).toISOString();
        conditions.push('di.analyzed_at >= ?');
        params.push(cutoffIso);
      }
    }

    const whereClause = conditions.length ? `WHERE ${conditions.join(' AND ')}` : '';
    const maxRows = Math.min(200, Math.max(1, Number(limit) || 50));

    const rows = db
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
        ${whereClause}
        ORDER BY di.analyzed_at DESC, di.id DESC
        LIMIT ?
      `)
      .all(...params, maxRows);

    res.json({
      batches: rows.map(parseInspectionRow),
      total: rows.length
    });
  } catch (err) {
    console.error('Batches list error:', err);
    res.status(500).json({ error: 'Failed to load batch history' });
  }
});

router.get('/:id', (req, res) => {
  try {
    const id = Number(req.params.id);
    const row = db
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
        WHERE di.id = ?
      `)
      .get(id);

    if (!row) {
      return res.status(404).json({ error: 'Inspection record not found' });
    }

    const parsed = parseInspectionRow(row);
    parsed.historical = findHistoricalIntelligence(parsed.defect_type, parsed, parsed.id);
    res.json({ batch: parsed });
  } catch (err) {
    console.error('Batch detail error:', err);
    res.status(500).json({ error: 'Failed to load batch details' });
  }
});

router.patch('/:id', (req, res) => {
  try {
    const id = Number(req.params.id);
    const { status, engineer_notes } = req.body || {};
    const existing = db.prepare('SELECT di.*, pb.batch_code FROM defect_inspections di JOIN production_batches pb ON pb.id = di.batch_id WHERE di.id = ?').get(id);
    if (!existing) {
      return res.status(404).json({ error: 'Inspection record not found' });
    }

    const nextStatus = status || existing.status;
    const nextNotes = engineer_notes !== undefined ? String(engineer_notes) : existing.engineer_notes;

    db.prepare('UPDATE defect_inspections SET status = ?, engineer_notes = ? WHERE id = ?').run(
      nextStatus,
      nextNotes,
      id
    );

    if (nextStatus === 'Resolved' && existing.status !== 'Resolved') {
      db.prepare('INSERT INTO activity_logs (inspection_id, event_type, message, created_at) VALUES (?, ?, ?, ?)').run(
        id,
        'resolved',
        `Corrective action verified for ${existing.batch_code} (${existing.defect_type})`,
        new Date().toISOString()
      );
    }

    res.json({ ok: true, id, status: nextStatus, engineer_notes: nextNotes });
  } catch (err) {
    console.error('Update batch error:', err);
    res.status(500).json({ error: 'Failed to update batch status' });
  }
});

router.delete('/:id', (req, res) => {
  try {
    const id = Number(req.params.id);
    const row = db.prepare('SELECT batch_id FROM defect_inspections WHERE id = ?').get(id);
    if (!row) return res.status(404).json({ error: 'Inspection not found' });
    db.prepare('DELETE FROM production_batches WHERE id = ?').run(row.batch_id);
    res.json({ ok: true });
  } catch (err) {
    console.error('Delete batch error:', err);
    res.status(500).json({ error: 'Failed to delete batch' });
  }
});

module.exports = router;

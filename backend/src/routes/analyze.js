const express = require('express');
const fs = require('fs');
const path = require('path');
const multer = require('multer');
const { db } = require('../db/database');
const { analyzeFabricImage } = require('../services/imageAnalyzer');
const { investigateRootCauses } = require('../services/rootCauseEngine');
const { findHistoricalIntelligence } = require('../services/historyIntelligence');

const router = express.Router();

const uploadDir = path.join(__dirname, '../../uploads');
if (!fs.existsSync(uploadDir)) {
  fs.mkdirSync(uploadDir, { recursive: true });
}

const storage = multer.diskStorage({
  destination: (req, file, cb) => cb(null, uploadDir),
  filename: (req, file, cb) => {
    const ext = path.extname(file.originalname) || '.png';
    const safeName = `fabric-${Date.now()}-${Math.round(Math.random() * 1e6)}${ext}`;
    cb(null, safeName);
  }
});

const upload = multer({
  storage,
  limits: { fileSize: 10 * 1024 * 1024 },
  fileFilter: (req, file, cb) => {
    const ok = /image\/(jpeg|jpg|png|webp)/i.test(file.mimetype);
    cb(ok ? null : new Error('Only JPG, PNG, and WEBP images are supported'), ok);
  }
});

router.post('/', upload.single('image'), async (req, res) => {
  try {
    const body = req.body || {};
    let absoluteImagePath;
    let publicImagePath;

    if (req.file) {
      absoluteImagePath = req.file.path;
      publicImagePath = `/uploads/${req.file.filename}`;
    } else if (body.sampleImage) {
      const cleanName = path.basename(String(body.sampleImage));
      const candidate = path.join(uploadDir, 'samples', cleanName);
      if (!fs.existsSync(candidate)) {
        return res.status(400).json({ error: 'Selected sample image not found' });
      }
      absoluteImagePath = candidate;
      publicImagePath = `/uploads/samples/${cleanName}`;
    } else {
      return res.status(400).json({ error: 'Please upload a fabric image or choose a sample' });
    }

    const params = {
      batch_code: body.batch_code || `PT-${Math.floor(1121 + Math.random() * 8800)}`,
      operator_name: body.operator_name || 'Bhavadharani',
      ink_type: body.ink_type || 'Reactive Ink',
      ink_viscosity: body.ink_viscosity || 'Medium (450 cP)',
      fabric_type: body.fabric_type || 'Cotton',
      fabric_gsm: Number(body.fabric_gsm || 180),
      temperature_c: Number(body.temperature_c ?? 160),
      curing_time_sec: Number(body.curing_time_sec ?? 60),
      printing_pressure_bar: Number(body.printing_pressure_bar ?? 2.5),
      mesh_count: Number(body.mesh_count || 120),
      ambient_humidity_pct: Number(body.ambient_humidity_pct || 55),
      print_speed_m_min: Number(body.print_speed_m_min || 12)
    };

    // Ensure unique batch code
    const existingBatch = db
      .prepare('SELECT id FROM production_batches WHERE batch_code = ?')
      .get(params.batch_code);
    if (existingBatch) {
      params.batch_code = `${params.batch_code}-${Date.now().toString().slice(-3)}`;
    }

    // Step 3: AI Defect Detection (OpenCV / Sharp CV)
    const detection = await analyzeFabricImage(absoluteImagePath, params);

    // Step 4 & 5: Root Cause Investigation & Corrective Actions
    const investigation = investigateRootCauses(detection.defectType, params);

    const nowIso = new Date().toISOString();

    const batchRes = db
      .prepare(`
        INSERT INTO production_batches (
          batch_code, operator_name, ink_type, ink_viscosity, fabric_type, fabric_gsm,
          temperature_c, curing_time_sec, printing_pressure_bar, mesh_count,
          ambient_humidity_pct, print_speed_m_min, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      `)
      .run(
        params.batch_code,
        params.operator_name,
        params.ink_type,
        params.ink_viscosity,
        params.fabric_type,
        params.fabric_gsm,
        params.temperature_c,
        params.curing_time_sec,
        params.printing_pressure_bar,
        params.mesh_count,
        params.ambient_humidity_pct,
        params.print_speed_m_min,
        nowIso
      );

    const inspRes = db
      .prepare(`
        INSERT INTO defect_inspections (
          batch_id, image_path, defect_detected, defect_type, confidence_pct, severity,
          bbox_x, bbox_y, bbox_w, bbox_h, cv_metrics, possible_root_causes,
          root_cause_factors, suggested_actions, primary_action, status, engineer_notes, analyzed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      `)
      .run(
        batchRes.lastInsertRowid,
        publicImagePath,
        detection.defectDetected ? 1 : 0,
        detection.defectType,
        detection.confidencePct,
        detection.severity,
        detection.bbox.x,
        detection.bbox.y,
        detection.bbox.w,
        detection.bbox.h,
        JSON.stringify(detection.cvMetrics),
        JSON.stringify(investigation.possibleRootCauses),
        JSON.stringify(investigation.rootCauseFactors),
        JSON.stringify(investigation.suggestedActions),
        investigation.primaryAction,
        detection.defectType === 'Uncertain' ? 'Investigating' : detection.defectDetected ? 'Open' : 'Resolved',
        '',
        nowIso
      );

    const inspectionId = Number(inspRes.lastInsertRowid);

    // Log activity entries
    const insertActivity = db.prepare(`
      INSERT INTO activity_logs (inspection_id, event_type, message, created_at)
      VALUES (?, ?, ?, ?)
    `);

    if (detection.defectType === 'Uncertain') {
      insertActivity.run(
        inspectionId,
        'analysis',
        `Inconclusive visual scan flagged for manual review (${params.batch_code})`,
        nowIso
      );
    } else if (detection.defectDetected) {
      insertActivity.run(
        inspectionId,
        'analysis',
        `${detection.defectType} defect analysed (${params.batch_code})`,
        nowIso
      );
      if (investigation.possibleRootCauses[0]) {
        insertActivity.run(
          inspectionId,
          'root_cause',
          `Root cause identified: ${investigation.possibleRootCauses[0]}`,
          new Date(Date.now() - 1000).toISOString()
        );
      }
      insertActivity.run(
        inspectionId,
        'corrective_action',
        'Corrective action suggested',
        new Date(Date.now() - 2000).toISOString()
      );
    } else {
      insertActivity.run(
        inspectionId,
        'resolved',
        `Batch ${params.batch_code} passed quality inspection`,
        nowIso
      );
    }

    // Step 6: Historical Defect Intelligence
    const historical = findHistoricalIntelligence(detection.defectType, params, inspectionId);

    const savedRecord = db
      .prepare(`
        SELECT di.*, pb.batch_code, pb.operator_name, pb.ink_type, pb.ink_viscosity,
          pb.fabric_type, pb.fabric_gsm, pb.temperature_c, pb.curing_time_sec,
          pb.printing_pressure_bar, pb.mesh_count, pb.ambient_humidity_pct, pb.print_speed_m_min
        FROM defect_inspections di
        JOIN production_batches pb ON pb.id = di.batch_id
        WHERE di.id = ?
      `)
      .get(inspectionId);

    res.status(201).json({
      inspection: {
        ...savedRecord,
        defect_detected: Boolean(savedRecord.defect_detected),
        cv_metrics: JSON.parse(savedRecord.cv_metrics || '{}'),
        possible_root_causes: JSON.parse(savedRecord.possible_root_causes || '[]'),
        root_cause_factors: JSON.parse(savedRecord.root_cause_factors || '[]'),
        suggested_actions: JSON.parse(savedRecord.suggested_actions || '[]'),
        engine: detection.engine,
        fallbackUsed: Boolean(detection.fallbackUsed),
        fallbackReason: detection.fallbackReason || null,
        secondaryDefects: detection.secondaryDefects || [],
        historical
      }
    });
  } catch (err) {
    console.error('Analyze error:', err);
    const status = err.statusCode && err.statusCode >= 400 && err.statusCode < 500 ? err.statusCode : 500;
    res.status(status).json({ error: err.message || 'Analysis failed' });
  }
});

module.exports = router;

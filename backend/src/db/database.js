const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { DatabaseSync } = require('node:sqlite');

const dataDir = path.join(__dirname, '../../data');
if (!fs.existsSync(dataDir)) {
  fs.mkdirSync(dataDir, { recursive: true });
}

const dbPath = path.join(dataDir, 'printtrace.db');
const db = new DatabaseSync(dbPath);

function initSchema() {
  db.exec(`
    PRAGMA foreign_keys = ON;

    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      full_name TEXT NOT NULL,
      email TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL DEFAULT '',
      auth_provider TEXT DEFAULT 'local',
      email_verified INTEGER NOT NULL DEFAULT 0,
      verification_code TEXT,
      verification_expires_at TEXT,
      avatar_url TEXT DEFAULT '',
      role TEXT DEFAULT 'Quality Engineer',
      plant_name TEXT DEFAULT 'Tiruppur Textile Unit A',
      created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS production_batches (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      batch_code TEXT UNIQUE NOT NULL,
      operator_name TEXT NOT NULL DEFAULT 'Bhavadharani',
      ink_type TEXT NOT NULL,
      ink_viscosity TEXT DEFAULT 'Medium (450 cP)',
      fabric_type TEXT NOT NULL,
      fabric_gsm INTEGER DEFAULT 180,
      temperature_c REAL NOT NULL,
      curing_time_sec INTEGER NOT NULL,
      printing_pressure_bar REAL NOT NULL,
      mesh_count INTEGER DEFAULT 120,
      ambient_humidity_pct INTEGER DEFAULT 55,
      print_speed_m_min REAL DEFAULT 12.0,
      created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS defect_inspections (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      batch_id INTEGER NOT NULL REFERENCES production_batches(id) ON DELETE CASCADE,
      image_path TEXT NOT NULL,
      defect_detected INTEGER NOT NULL DEFAULT 1,
      defect_type TEXT NOT NULL,
      confidence_pct REAL NOT NULL,
      severity TEXT NOT NULL,
      bbox_x REAL DEFAULT 25,
      bbox_y REAL DEFAULT 22,
      bbox_w REAL DEFAULT 50,
      bbox_h REAL DEFAULT 55,
      cv_metrics TEXT DEFAULT '{}',
      possible_root_causes TEXT NOT NULL DEFAULT '[]',
      root_cause_factors TEXT NOT NULL DEFAULT '[]',
      suggested_actions TEXT NOT NULL DEFAULT '[]',
      primary_action TEXT NOT NULL,
      status TEXT DEFAULT 'Open',
      engineer_notes TEXT DEFAULT '',
      analyzed_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS activity_logs (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      inspection_id INTEGER REFERENCES defect_inspections(id) ON DELETE SET NULL,
      event_type TEXT NOT NULL,
      message TEXT NOT NULL,
      created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS system_settings (
      key TEXT PRIMARY KEY,
      value TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
  `);
}

function seedDatabase() {
  const countRow = db.prepare('SELECT COUNT(*) AS count FROM production_batches').get();
  if (countRow.count > 0) return;

  const now = Date.now();
  const min = 60 * 1000;
  const hour = 60 * min;
  const day = 24 * hour;

  // Seed default system settings
  const insertSetting = db.prepare(`
    INSERT OR REPLACE INTO system_settings (key, value, updated_at) VALUES (?, ?, ?)
  `);
  const defaultSettings = {
    operatorName: 'Bhavadharani',
    plantName: 'Tiruppur Textile Unit A',
    confidenceThreshold: '75',
    autoAlertDefectRate: '10',
    preferredAiEngine: 'hybrid',
    curingTempMinC: '165',
    curingTimeMinSec: '90',
    notificationsEnabled: 'true'
  };
  const nowIso = new Date(now).toISOString();
  for (const [k, v] of Object.entries(defaultSettings)) {
    insertSetting.run(k, v, nowIso);
  }

  const insertBatch = db.prepare(`
    INSERT INTO production_batches (
      batch_code, operator_name, ink_type, ink_viscosity, fabric_type, fabric_gsm,
      temperature_c, curing_time_sec, printing_pressure_bar, mesh_count,
      ambient_humidity_pct, print_speed_m_min, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `);

  const insertInspection = db.prepare(`
    INSERT INTO defect_inspections (
      batch_id, image_path, defect_detected, defect_type, confidence_pct, severity,
      bbox_x, bbox_y, bbox_w, bbox_h, cv_metrics, possible_root_causes,
      root_cause_factors, suggested_actions, primary_action, status, engineer_notes, analyzed_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `);

  const insertActivity = db.prepare(`
    INSERT INTO activity_logs (inspection_id, event_type, message, created_at)
    VALUES (?, ?, ?, ?)
  `);

  // Distribute 120 realistic batches across the last 7 days (Mon-Sun style)
  // 10 defective batches out of 120 => 8.3% defect rate, 91.7% quality score
  const defectCases = [
    {
      dayOffset: 6,
      inkType: 'Plastisol Ink',
      viscosity: 'High (820 cP)',
      fabricType: 'Cotton',
      gsm: 180,
      temp: 152,
      curing: 55,
      pressure: 2.3,
      mesh: 110,
      humidity: 58,
      speed: 14,
      defectType: 'Cracking',
      confidence: 92.4,
      severity: 'High',
      imagePath: '/uploads/samples/sample-cracking.png',
      bbox: [24, 22, 48, 52],
      causes: ['Insufficient curing time', 'Curing oven below 165 °C gelation point', 'Thick ink deposit on 110 mesh'],
      factors: [
        { factor: 'Curing Temperature', impact: 88, status: 'Critical', detail: '152 °C is 13 °C below Plastisol fusion threshold (165 °C).' },
        { factor: 'Curing Duration', impact: 79, status: 'Warning', detail: '55 sec dwell time insufficient for full polymer cross-linking.' },
        { factor: 'Ink Viscosity', impact: 54, status: 'Moderate', detail: 'High viscosity (820 cP) creates brittle thick film.' }
      ],
      actions: [
        'Increase curing oven temperature to 165–170 °C and extend dwell time to 90 sec.',
        'Perform wash-and-stretch test on cured sample before resuming batch.',
        'Switch to 140–156 mesh screen or add 2% curable reducer to lower deposit thickness.'
      ],
      primaryAction: 'Increase curing temperature to 168 °C and run stretch test.',
      status: 'Resolved'
    },
    {
      dayOffset: 5,
      inkType: 'Water-Based Ink',
      viscosity: 'Low (210 cP)',
      fabricType: 'Polyester-Cotton Blend',
      gsm: 160,
      temp: 165,
      curing: 90,
      pressure: 3.8,
      mesh: 90,
      humidity: 78,
      speed: 11,
      defectType: 'Bleeding',
      confidence: 89.7,
      severity: 'High',
      imagePath: '/uploads/samples/sample-bleeding.png',
      bbox: [20, 24, 56, 50],
      causes: ['Excessive printing pressure (3.8 bar)', 'Low ink viscosity causing capillary wicking', 'High ambient humidity (78%)'],
      factors: [
        { factor: 'Printing Pressure', impact: 91, status: 'Critical', detail: '3.8 bar forces low-viscosity ink laterally along fabric yarns.' },
        { factor: 'Ink Viscosity', impact: 82, status: 'Critical', detail: '210 cP is too fluid for 90 mesh open-weave screen.' },
        { factor: 'Ambient Humidity', impact: 68, status: 'Warning', detail: '78% RH slows flash evaporation and amplifies capillary halo.' }
      ],
      actions: [
        'Reduce squeegee pressure from 3.8 bar to 2.4–2.8 bar.',
        'Increase water-based ink viscosity using thickener (target 380–450 cP) and use 156 mesh.',
        'Reduce print room humidity below 60% RH and verify flash dryer pre-heating.'
      ],
      primaryAction: 'Lower printing pressure to 2.6 bar and thicken ink to 420 cP.',
      status: 'Resolved'
    },
    {
      dayOffset: 4,
      inkType: 'Discharge Ink',
      viscosity: 'Medium (410 cP)',
      fabricType: 'Cotton',
      gsm: 190,
      temp: 192,
      curing: 135,
      pressure: 2.6,
      mesh: 120,
      humidity: 52,
      speed: 10,
      defectType: 'Fading',
      confidence: 87.3,
      severity: 'Medium',
      imagePath: '/uploads/samples/sample-fading.png',
      bbox: [18, 18, 62, 60],
      causes: ['Over-curing temperature (192 °C)', 'Expired or under-activated discharge agent', 'Excessive squeegee speed'],
      factors: [
        { factor: 'Thermal Degradation', impact: 84, status: 'Critical', detail: '192 °C for 135 sec oxidizes pigment brilliance.' },
        { factor: 'Activator Ratio', impact: 71, status: 'Warning', detail: 'Verify ZFS activator concentration (6%) mixed within 4 hours.' }
      ],
      actions: [
        'Lower dryer peak temperature to 165–172 °C and set dwell time to 95 sec.',
        'Prepare fresh discharge ink batch with calibrated 6% activator.',
        'Check pigment dispersion and run spectrophotometer Delta-E check.'
      ],
      primaryAction: 'Reduce oven temp to 170 °C and refresh discharge activator mix.',
      status: 'Resolved'
    },
    {
      dayOffset: 4,
      inkType: 'Reactive Ink',
      viscosity: 'Medium (440 cP)',
      fabricType: 'Cotton',
      gsm: 180,
      temp: 158,
      curing: 65,
      pressure: 2.4,
      mesh: 120,
      humidity: 56,
      speed: 12,
      defectType: 'Cracking',
      confidence: 90.1,
      severity: 'High',
      imagePath: '/uploads/samples/sample-cracking.png',
      bbox: [26, 20, 46, 52],
      causes: ['Low curing temperature (158 °C)', 'Insufficient curing time (65 sec)', 'Binder cross-linking incomplete'],
      factors: [
        { factor: 'Curing Temperature', impact: 86, status: 'Critical', detail: '158 °C failed to fully cure reactive binder layer.' },
        { factor: 'Curing Duration', impact: 80, status: 'Critical', detail: '65 sec falls short of 90–110 sec recommended window.' }
      ],
      actions: [
        'Increase curing temperature to 168–175 °C and dwell time to 95 sec.',
        'Check reactive binder-to-ink ratio and pre-wash fabric sizing removal.'
      ],
      primaryAction: 'Raise curing temperature to 170 °C and extend time to 95 sec.',
      status: 'Resolved'
    },
    {
      dayOffset: 3,
      inkType: 'Silicone Ink',
      viscosity: 'High (760 cP)',
      fabricType: 'Polyester',
      gsm: 150,
      temp: 162,
      curing: 95,
      pressure: 1.7,
      mesh: 160,
      humidity: 44,
      speed: 16,
      defectType: 'Pinholes',
      confidence: 91.8,
      severity: 'Medium',
      imagePath: '/uploads/samples/sample-pinholes.png',
      bbox: [22, 26, 52, 48],
      causes: ['Trapped air micro-bubbles in silicone ink', 'High mesh tension / clogged 160 mesh', 'Fast squeegee flood stroke (16 m/min)'],
      factors: [
        { factor: 'Print Speed & Air Entrapment', impact: 85, status: 'Critical', detail: '16 m/min stroke traps air pockets against textured polyester.' },
        { factor: 'Low Squeegee Pressure', impact: 74, status: 'Warning', detail: '1.7 bar insufficient to shear micro-voids through 160 mesh.' }
      ],
      actions: [
        'Vacuum degas silicone ink for 10 mins before loading screen.',
        'Reduce print speed to 10–12 m/min and increase pressure to 2.3 bar.',
        'Clean screen mesh openings and verify emulsion stencil smoothness.'
      ],
      primaryAction: 'Degas ink, lower print speed to 11 m/min, and raise pressure to 2.3 bar.',
      status: 'Investigating'
    },
    {
      dayOffset: 2,
      inkType: 'Plastisol Ink',
      viscosity: 'High (790 cP)',
      fabricType: 'Cotton',
      gsm: 200,
      temp: 168,
      curing: 95,
      pressure: 1.5,
      mesh: 156,
      humidity: 50,
      speed: 15,
      defectType: 'Uneven Coverage',
      confidence: 88.5,
      severity: 'Medium',
      imagePath: '/uploads/samples/sample-uneven.png',
      bbox: [15, 20, 68, 58],
      causes: ['Insufficient squeegee pressure (1.5 bar)', 'Uneven platen leveling / worn squeegee blade', 'High ink viscosity for 156 mesh'],
      factors: [
        { factor: 'Printing Pressure', impact: 89, status: 'Critical', detail: '1.5 bar yields patchy ink transfer across heavy 200 GSM cotton.' },
        { factor: 'Squeegee Angle & Blade', impact: 72, status: 'Warning', detail: 'Verify 70-durometer blade sharpness and platen flatness.' }
      ],
      actions: [
        'Increase squeegee pressure to 2.5–2.8 bar and set 15° blade angle.',
        'Inspect squeegee edge for nicks and re-level printing pallet.',
        'Consider double-stroke print with flash cure between passes.'
      ],
      primaryAction: 'Increase pressure to 2.6 bar and inspect squeegee blade alignment.',
      status: 'Resolved'
    },
    {
      dayOffset: 1,
      inkType: 'Water-Based Ink',
      viscosity: 'Low (240 cP)',
      fabricType: 'Linen Blend',
      gsm: 170,
      temp: 164,
      curing: 85,
      pressure: 3.6,
      mesh: 110,
      humidity: 74,
      speed: 12,
      defectType: 'Bleeding',
      confidence: 86.2,
      severity: 'Medium',
      imagePath: '/uploads/samples/sample-bleeding.png',
      bbox: [22, 22, 54, 52],
      causes: ['High squeegee pressure (3.6 bar)', 'High humidity slowing ink set', 'Coarse linen weave wicking'],
      factors: [
        { factor: 'Printing Pressure', impact: 83, status: 'Critical', detail: '3.6 bar drives water-based ink beyond stencil edge.' },
        { factor: 'Humidity', impact: 70, status: 'Warning', detail: '74% RH delays surface set.' }
      ],
      actions: [
        'Lower pressure to 2.4 bar and switch to 156 mesh.',
        'Add 1.5% anti-wicking thickener and pre-dry linen substrate.'
      ],
      primaryAction: 'Reduce squeegee pressure to 2.4 bar and use 156 mesh.',
      status: 'Resolved'
    },
    {
      dayOffset: 1,
      inkType: 'Reactive Ink',
      viscosity: 'Medium (460 cP)',
      fabricType: 'Cotton',
      gsm: 185,
      temp: 156,
      curing: 58,
      pressure: 2.5,
      mesh: 120,
      humidity: 54,
      speed: 13,
      defectType: 'Cracking',
      confidence: 91.2,
      severity: 'High',
      imagePath: '/uploads/samples/sample-cracking.png',
      bbox: [24, 24, 48, 50],
      causes: ['Insufficient curing time (58 sec)', 'Low temperature (156 °C)', 'Sub-optimal binder flexibility'],
      factors: [
        { factor: 'Curing Time', impact: 90, status: 'Critical', detail: '58 sec dwell is 35% shorter than optimal reactive cure.' },
        { factor: 'Oven Temperature', impact: 82, status: 'Critical', detail: '156 °C is below 165 °C reactive fixation minimum.' }
      ],
      actions: [
        'Extend curing time to 90–105 sec and raise temperature to 168 °C.',
        'Verify infrared pyrometer reading directly on fabric surface.'
      ],
      primaryAction: 'Increase curing time to 95 sec and raise temp to 168 °C.',
      status: 'Open'
    },
    {
      dayOffset: 0,
      inkType: 'Pigment Ink',
      viscosity: 'Medium (430 cP)',
      fabricType: 'Cotton',
      gsm: 175,
      temp: 170,
      curing: 90,
      pressure: 1.8,
      mesh: 140,
      humidity: 48,
      speed: 14,
      defectType: 'Pinholes',
      confidence: 88.9,
      severity: 'Medium',
      imagePath: '/uploads/samples/sample-pinholes.png',
      bbox: [25, 25, 50, 48],
      causes: ['Lint/dust particles on cotton surface', 'Micro-bubbles in pigment dispersion', 'Low flood pressure'],
      factors: [
        { factor: 'Substrate Contamination', impact: 81, status: 'Warning', detail: 'Cotton lint fibers block ink wetting in isolated spots.' },
        { factor: 'Ink Degassing', impact: 69, status: 'Moderate', detail: 'Minor air pockets detected in print film.' }
      ],
      actions: [
        'Run lint-roller pre-clean on cotton garments before loading platen.',
        'Filter ink through 200-mesh strainer and add 0.5% defoamer.'
      ],
      primaryAction: 'Pre-clean fabric lint and filter pigment ink with defoamer.',
      status: 'Open'
    },
    // Most recent batch (#120) — Featured on initial Dashboard matching reference layout!
    {
      dayOffset: 0,
      minutesAgo: 2,
      inkType: 'Reactive Ink',
      viscosity: 'Medium (480 cP)',
      fabricType: 'Cotton',
      gsm: 180,
      temp: 160,
      curing: 60,
      pressure: 2.5,
      mesh: 120,
      humidity: 55,
      speed: 12,
      defectType: 'Cracking',
      confidence: 94.6,
      severity: 'High',
      imagePath: '/uploads/samples/sample-cracking.png',
      bbox: [27, 25, 45, 50],
      causes: ['Insufficient curing time', 'Low temperature', 'Ink compatibility issue'],
      factors: [
        { factor: 'Insufficient Curing Time', impact: 92, status: 'Critical', detail: '60 sec curing duration is below the 90 sec threshold for Reactive Ink on 180 GSM Cotton.' },
        { factor: 'Low Curing Temperature', impact: 84, status: 'Critical', detail: '160 °C dryer setting under-cures the binder film, causing micro-fissures under flex.' },
        { factor: 'Ink Compatibility Issue', impact: 67, status: 'Warning', detail: 'Reactive Ink binder flexibility should be verified with current cotton pre-treatment.' }
      ],
      actions: [
        'Increase curing time from 60 sec to 90–105 sec and raise dryer temperature to 168–172 °C.',
        'Check Reactive Ink compatibility & binder ratio with the cotton fabric pre-treatment batch.',
        'Perform a 3-cycle stretch & wash fastness test before continuing full production run.'
      ],
      primaryAction: 'Increase curing time and check ink compatibility.',
      status: 'Open'
    }
  ];

  // Create 110 passing batches + 10 defective batches = 120 total batches
  const inks = ['Reactive Ink', 'Plastisol Ink', 'Water-Based Ink', 'Discharge Ink', 'Silicone Ink'];
  const fabrics = ['Cotton', 'Polyester-Cotton Blend', 'Polyester', 'Organic Cotton'];

  let batchNum = 1001;
  // Distribute 110 clean batches across 7 days (days 6 down to 0)
  const cleanPerDay = [16, 16, 15, 16, 16, 15, 16]; // sum = 110
  for (let d = 6; d >= 0; d--) {
    const count = cleanPerDay[6 - d];
    for (let i = 0; i < count; i++) {
      const ts = new Date(now - d * day - (i + 1) * 28 * min).toISOString();
      const ink = inks[(batchNum + i) % inks.length];
      const fabric = fabrics[(batchNum + d) % fabrics.length];
      const batchCode = `PT-${batchNum++}`;
      const res = insertBatch.run(
        batchCode,
        'Bhavadharani',
        ink,
        'Medium (440 cP)',
        fabric,
        180,
        170,
        95,
        2.5,
        120,
        52,
        11.5,
        ts
      );
      insertInspection.run(
        res.lastInsertRowid,
        '/uploads/samples/sample-clean.png',
        0,
        'No Defect',
        97.8,
        'None',
        0, 0, 0, 0,
        JSON.stringify({ crackScore: 6, bleedScore: 5, fadeScore: 8, pinholeScore: 4, unevenScore: 7 }),
        JSON.stringify([]),
        JSON.stringify([]),
        JSON.stringify(['Parameters within optimal operating range. Continue standard QC checks.']),
        'Quality passed — maintain current curing and pressure settings.',
        'Resolved',
        'Routine pass',
        ts
      );
    }
  }

  // Insert the 10 defective batches
  let lastInspectionId = null;
  defectCases.forEach((c, idx) => {
    const tsMs = c.minutesAgo
      ? now - c.minutesAgo * min
      : now - c.dayOffset * day - (idx + 1) * 45 * min;
    const ts = new Date(tsMs).toISOString();
    const batchCode = `PT-${batchNum++}`;
    const res = insertBatch.run(
      batchCode,
      'Bhavadharani',
      c.inkType,
      c.viscosity,
      c.fabricType,
      c.gsm,
      c.temp,
      c.curing,
      c.pressure,
      c.mesh,
      c.humidity,
      c.speed,
      ts
    );
    const inspRes = insertInspection.run(
      res.lastInsertRowid,
      c.imagePath,
      1,
      c.defectType,
      c.confidence,
      c.severity,
      c.bbox[0], c.bbox[1], c.bbox[2], c.bbox[3],
      JSON.stringify({
        crackScore: c.defectType === 'Cracking' ? 89 : 14,
        bleedScore: c.defectType === 'Bleeding' ? 87 : 12,
        fadeScore: c.defectType === 'Fading' ? 85 : 15,
        pinholeScore: c.defectType === 'Pinholes' ? 88 : 11,
        unevenScore: c.defectType === 'Uneven Coverage' ? 86 : 16
      }),
      JSON.stringify(c.causes),
      JSON.stringify(c.factors),
      JSON.stringify(c.actions),
      c.primaryAction,
      c.status,
      '',
      ts
    );
    lastInspectionId = inspRes.lastInsertRowid;
  });

  // Seed Recent Activity logs matching the latest inspection
  insertActivity.run(lastInspectionId, 'analysis', 'Cracking defect analysed', new Date(now - 2 * min).toISOString());
  insertActivity.run(lastInspectionId, 'root_cause', 'Root cause identified: Low curing time', new Date(now - 2 * min - 15000).toISOString());
  insertActivity.run(lastInspectionId, 'corrective_action', 'Corrective action suggested', new Date(now - 3 * min).toISOString());
  insertActivity.run(lastInspectionId - 1, 'analysis', 'Pinholes defect analysed on Cotton (PT-1119)', new Date(now - 45 * min).toISOString());
  insertActivity.run(lastInspectionId - 2, 'root_cause', 'Root cause identified: Insufficient curing time (PT-1118)', new Date(now - 1 * day).toISOString());
}

function migrateUsersTable() {
  const cols = db.prepare('PRAGMA table_info(users)').all().map((c) => c.name);
  const additions = [
    ['auth_provider', "TEXT DEFAULT 'local'"],
    ['email_verified', 'INTEGER NOT NULL DEFAULT 1'],
    ['verification_code', 'TEXT'],
    ['verification_expires_at', 'TEXT'],
    ['avatar_url', "TEXT DEFAULT ''"]
  ];
  for (const [name, def] of additions) {
    if (!cols.includes(name)) {
      db.exec(`ALTER TABLE users ADD COLUMN ${name} ${def}`);
    }
  }
}

function seedDefaultUser() {
  const userCount = db.prepare('SELECT COUNT(*) AS count FROM users').get();
  if (userCount.count === 0) {
    const salt = crypto.randomBytes(16).toString('hex');
    const hash = crypto.scryptSync('PrintTrace@2025', salt, 64).toString('hex');
    db.prepare(`
      INSERT INTO users (full_name, email, password_hash, auth_provider, email_verified, role, plant_name, created_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    `).run(
      'Bhavadharani',
      'bhavadharani@printtrace.ai',
      `${salt}:${hash}`,
      'local',
      1,
      'Lead Quality Engineer',
      'Tiruppur Textile Unit A',
      new Date().toISOString()
    );
  }
}

initSchema();
migrateUsersTable();
seedDefaultUser();
seedDatabase();

module.exports = { db };

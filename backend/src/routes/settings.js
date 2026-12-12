const express = require('express');
const { db } = require('../db/database');

const router = express.Router();

router.get('/', (req, res) => {
  try {
    const rows = db.prepare('SELECT key, value, updated_at FROM system_settings').all();
    const settings = {};
    for (const row of rows) {
      settings[row.key] = row.value;
    }
    res.json({ settings });
  } catch (err) {
    console.error('Get settings error:', err);
    res.status(500).json({ error: 'Failed to load settings' });
  }
});

router.put('/', (req, res) => {
  try {
    const updates = req.body || {};
    const nowIso = new Date().toISOString();
    const upsert = db.prepare('INSERT OR REPLACE INTO system_settings (key, value, updated_at) VALUES (?, ?, ?)');
    for (const [key, value] of Object.entries(updates)) {
      upsert.run(key, String(value), nowIso);
    }
    const rows = db.prepare('SELECT key, value FROM system_settings').all();
    const settings = {};
    for (const row of rows) settings[row.key] = row.value;
    res.json({ settings });
  } catch (err) {
    console.error('Update settings error:', err);
    res.status(500).json({ error: 'Failed to save settings' });
  }
});

module.exports = router;

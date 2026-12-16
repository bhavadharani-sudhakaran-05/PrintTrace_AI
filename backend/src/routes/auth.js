const express = require('express');
const crypto = require('crypto');
const { db } = require('../db/database');

const router = express.Router();
const TOKEN_SECRET = process.env.AUTH_SECRET || 'printtrace-ai-dev-secret-2026';

function hashPassword(password) {
  const salt = crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(password, salt, 64).toString('hex');
  return `${salt}:${hash}`;
}

function verifyPassword(password, stored) {
  if (!stored || !stored.includes(':')) return false;
  const [salt, key] = stored.split(':');
  const derived = crypto.scryptSync(password, salt, 64);
  const keyBuf = Buffer.from(key, 'hex');
  if (derived.length !== keyBuf.length) return false;
  return crypto.timingSafeEqual(derived, keyBuf);
}

function signToken(user) {
  const payload = Buffer.from(
    JSON.stringify({
      id: user.id,
      email: user.email,
      full_name: user.full_name,
      exp: Date.now() + 7 * 24 * 60 * 60 * 1000
    })
  ).toString('base64url');
  const sig = crypto.createHmac('sha256', TOKEN_SECRET).update(payload).digest('base64url');
  return `${payload}.${sig}`;
}

function verifyToken(token) {
  if (!token || !token.includes('.')) return null;
  const [payload, sig] = token.split('.');
  const expected = crypto.createHmac('sha256', TOKEN_SECRET).update(payload).digest('base64url');
  if (sig !== expected) return null;
  const data = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'));
  if (!data.exp || Date.now() > data.exp) return null;
  return data;
}

function sanitizeUser(u) {
  return {
    id: u.id,
    full_name: u.full_name,
    email: u.email,
    role: u.role,
    plant_name: u.plant_name,
    created_at: u.created_at
  };
}

router.post('/register', (req, res) => {
  try {
    const { full_name, email, password, role, plant_name } = req.body || {};
    const cleanName = String(full_name || '').trim();
    const cleanEmail = String(email || '').trim().toLowerCase();
    const cleanPass = String(password || '');

    if (!cleanName || !cleanEmail || cleanPass.length < 6) {
      return res.status(400).json({
        error: 'Please enter full name, valid email, and a password of at least 6 characters.'
      });
    }

    const existing = db.prepare('SELECT id FROM users WHERE email = ?').get(cleanEmail);
    if (existing) {
      return res.status(409).json({ error: 'An account with this email already exists.' });
    }

    const nowIso = new Date().toISOString();
    const resInsert = db
      .prepare(`
        INSERT INTO users (full_name, email, password_hash, role, plant_name, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
      `)
      .run(
        cleanName,
        cleanEmail,
        hashPassword(cleanPass),
        String(role || 'Quality Engineer').trim(),
        String(plant_name || 'Tiruppur Textile Unit A').trim(),
        nowIso
      );

    const user = db.prepare('SELECT * FROM users WHERE id = ?').get(resInsert.lastInsertRowid);
    const token = signToken(user);

    res.status(201).json({ token, user: sanitizeUser(user) });
  } catch (err) {
    console.error('Register error:', err);
    res.status(500).json({ error: 'Registration failed' });
  }
});

router.post('/login', (req, res) => {
  try {
    const { email, password } = req.body || {};
    const cleanEmail = String(email || '').trim().toLowerCase();
    const cleanPass = String(password || '');

    if (!cleanEmail || !cleanPass) {
      return res.status(400).json({ error: 'Email and password are required.' });
    }

    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
    if (!user || !verifyPassword(cleanPass, user.password_hash)) {
      return res.status(401).json({ error: 'Invalid email or password.' });
    }

    const token = signToken(user);
    res.json({ token, user: sanitizeUser(user) });
  } catch (err) {
    console.error('Login error:', err);
    res.status(500).json({ error: 'Login failed' });
  }
});

router.post('/oauth-demo', (req, res) => {
  try {
    const { provider = 'Google' } = req.body || {};
    const user = db.prepare('SELECT * FROM users ORDER BY id ASC LIMIT 1').get();
    if (!user) {
      return res.status(404).json({ error: 'Default user not configured.' });
    }
    const token = signToken(user);
    res.json({ token, user: sanitizeUser(user), provider });
  } catch (err) {
    res.status(500).json({ error: 'Sign-in failed' });
  }
});

router.get('/me', (req, res) => {
  try {
    const header = req.headers.authorization || '';
    const token = header.startsWith('Bearer ') ? header.slice(7) : '';
    const decoded = verifyToken(token);
    if (!decoded) {
      return res.status(401).json({ error: 'Invalid or expired session' });
    }
    const user = db.prepare('SELECT * FROM users WHERE id = ?').get(decoded.id);
    if (!user) {
      return res.status(401).json({ error: 'User not found' });
    }
    res.json({ user: sanitizeUser(user) });
  } catch (err) {
    res.status(401).json({ error: 'Unauthorized' });
  }
});

module.exports = { router, hashPassword };

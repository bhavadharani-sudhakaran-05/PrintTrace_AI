const express = require('express');
const crypto = require('crypto');
const { db } = require('../db/database');
const {
  isSmtpConfigured,
  sendVerificationEmail,
  sendPasswordResetEmail
} = require('../services/mailer');

const router = express.Router();
const TOKEN_SECRET = process.env.AUTH_SECRET || 'printtrace-ai-dev-secret-2026';
const FRONTEND_URL = process.env.FRONTEND_URL || 'http://localhost:5173';
const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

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

function signPayload(obj, ttlMs) {
  const payload = Buffer.from(
    JSON.stringify({ ...obj, exp: Date.now() + ttlMs })
  ).toString('base64url');
  const sig = crypto.createHmac('sha256', TOKEN_SECRET).update(payload).digest('base64url');
  return `${payload}.${sig}`;
}

function verifySignedPayload(token) {
  if (!token || !token.includes('.')) return null;
  const [payload, sig] = token.split('.');
  const expected = crypto.createHmac('sha256', TOKEN_SECRET).update(payload).digest('base64url');
  if (sig !== expected) return null;
  const data = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'));
  if (!data.exp || Date.now() > data.exp) return null;
  return data;
}

function signUserToken(user) {
  return signPayload(
    { id: user.id, email: user.email, full_name: user.full_name },
    7 * 24 * 60 * 60 * 1000
  );
}

function sanitizeUser(u) {
  return {
    id: u.id,
    full_name: u.full_name,
    email: u.email,
    auth_provider: u.auth_provider || 'local',
    email_verified: Boolean(u.email_verified),
    avatar_url: u.avatar_url || '',
    role: u.role,
    plant_name: u.plant_name,
    created_at: u.created_at
  };
}

function isGoogleConfigured() {
  return Boolean(process.env.GOOGLE_CLIENT_ID && process.env.GOOGLE_CLIENT_SECRET);
}

function isGithubConfigured() {
  return Boolean(process.env.GITHUB_CLIENT_ID && process.env.GITHUB_CLIENT_SECRET);
}

function generateOtp() {
  return String(crypto.randomInt(100000, 999999));
}

function upsertOAuthUser({ email, fullName, provider, avatarUrl = '' }) {
  const cleanEmail = String(email).trim().toLowerCase();
  const cleanName = String(fullName || cleanEmail.split('@')[0]).trim();
  const existing = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
  const nowIso = new Date().toISOString();

  if (existing) {
    db.prepare(`
      UPDATE users
      SET full_name = ?, auth_provider = ?, email_verified = 1, avatar_url = ?
      WHERE id = ?
    `).run(cleanName || existing.full_name, provider, avatarUrl || existing.avatar_url || '', existing.id);
    return db.prepare('SELECT * FROM users WHERE id = ?').get(existing.id);
  }

  const resInsert = db
    .prepare(`
      INSERT INTO users (
        full_name, email, password_hash, auth_provider, email_verified, avatar_url, role, plant_name, created_at
      ) VALUES (?, ?, '', ?, 1, ?, 'Quality Engineer', 'Tiruppur Textile Unit A', ?)
    `)
    .run(cleanName, cleanEmail, provider, avatarUrl, nowIso);

  return db.prepare('SELECT * FROM users WHERE id = ?').get(resInsert.lastInsertRowid);
}

// Report real-time auth capabilities
router.get('/providers', (req, res) => {
  res.json({
    google: isGoogleConfigured(),
    github: isGithubConfigured(),
    smtp: isSmtpConfigured(),
    googleCallbackUrl: process.env.GOOGLE_REDIRECT_URI || 'http://localhost:5000/api/auth/google/callback',
    githubCallbackUrl: process.env.GITHUB_REDIRECT_URI || 'http://localhost:5000/api/auth/github/callback'
  });
});

// Real Email Registration
router.post('/register', async (req, res) => {
  try {
    const { full_name, email, password, role, plant_name } = req.body || {};
    const cleanName = String(full_name || '').trim();
    const cleanEmail = String(email || '').trim().toLowerCase();
    const cleanPass = String(password || '');

    if (!cleanName || !EMAIL_REGEX.test(cleanEmail) || cleanPass.length < 6) {
      return res.status(400).json({
        error: 'Please enter your full name, a valid email address, and a password of at least 6 characters.'
      });
    }

    const existing = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
    if (existing && existing.email_verified) {
      return res.status(409).json({ error: 'An account with this email already exists. Please login instead.' });
    }

    const nowIso = new Date().toISOString();
    const smtpActive = isSmtpConfigured();
    const otp = smtpActive ? generateOtp() : null;
    const expiresAt = smtpActive ? new Date(Date.now() + 10 * 60 * 1000).toISOString() : null;
    const passwordHash = hashPassword(cleanPass);

    let userId;
    if (existing) {
      db.prepare(`
        UPDATE users
        SET full_name = ?, password_hash = ?, auth_provider = 'local',
            email_verified = ?, verification_code = ?, verification_expires_at = ?,
            role = ?, plant_name = ?
        WHERE id = ?
      `).run(
        cleanName,
        passwordHash,
        smtpActive ? 0 : 1,
        otp,
        expiresAt,
        String(role || 'Quality Engineer').trim(),
        String(plant_name || 'Tiruppur Textile Unit A').trim(),
        existing.id
      );
      userId = existing.id;
    } else {
      const ins = db
        .prepare(`
          INSERT INTO users (
            full_name, email, password_hash, auth_provider, email_verified,
            verification_code, verification_expires_at, role, plant_name, created_at
          ) VALUES (?, ?, ?, 'local', ?, ?, ?, ?, ?, ?)
        `)
        .run(
          cleanName,
          cleanEmail,
          passwordHash,
          smtpActive ? 0 : 1,
          otp,
          expiresAt,
          String(role || 'Quality Engineer').trim(),
          String(plant_name || 'Tiruppur Textile Unit A').trim(),
          nowIso
        );
      userId = ins.lastInsertRowid;
    }

    if (smtpActive) {
      await sendVerificationEmail(cleanEmail, cleanName, otp);
      return res.status(201).json({
        requiresVerification: true,
        email: cleanEmail,
        message: `Verification code sent to ${cleanEmail}. Please check your inbox.`
      });
    }

    const user = db.prepare('SELECT * FROM users WHERE id = ?').get(userId);
    const token = signUserToken(user);
    return res.status(201).json({
      requiresVerification: false,
      token,
      user: sanitizeUser(user)
    });
  } catch (err) {
    console.error('Register error:', err);
    res.status(500).json({ error: err.message || 'Registration failed' });
  }
});

// Verify 6-digit OTP sent to real email
router.post('/verify-email', (req, res) => {
  try {
    const cleanEmail = String(req.body?.email || '').trim().toLowerCase();
    const code = String(req.body?.code || '').trim();

    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
    if (!user) return res.status(404).json({ error: 'Account not found.' });
    if (user.email_verified) {
      return res.json({ token: signUserToken(user), user: sanitizeUser(user) });
    }
    if (!user.verification_code || user.verification_code !== code) {
      return res.status(400).json({ error: 'Invalid verification code.' });
    }
    if (user.verification_expires_at && new Date(user.verification_expires_at).getTime() < Date.now()) {
      return res.status(400).json({ error: 'Verification code expired. Please request a new code.' });
    }

    db.prepare(`
      UPDATE users
      SET email_verified = 1, verification_code = NULL, verification_expires_at = NULL
      WHERE id = ?
    `).run(user.id);

    const updated = db.prepare('SELECT * FROM users WHERE id = ?').get(user.id);
    res.json({ token: signUserToken(updated), user: sanitizeUser(updated) });
  } catch (err) {
    res.status(500).json({ error: 'Email verification failed' });
  }
});

router.post('/resend-code', async (req, res) => {
  try {
    if (!isSmtpConfigured()) {
      return res.status(400).json({ error: 'SMTP email service is not configured in backend/.env.' });
    }
    const cleanEmail = String(req.body?.email || '').trim().toLowerCase();
    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
    if (!user) return res.status(404).json({ error: 'Account not found.' });

    const otp = generateOtp();
    const expiresAt = new Date(Date.now() + 10 * 60 * 1000).toISOString();
    db.prepare('UPDATE users SET verification_code = ?, verification_expires_at = ? WHERE id = ?').run(
      otp,
      expiresAt,
      user.id
    );
    await sendVerificationEmail(cleanEmail, user.full_name, otp);
    res.json({ ok: true, message: `A fresh verification code was sent to ${cleanEmail}.` });
  } catch (err) {
    res.status(500).json({ error: err.message || 'Failed to resend verification email' });
  }
});

// Real Email + Password Login
router.post('/login', (req, res) => {
  try {
    const cleanEmail = String(req.body?.email || '').trim().toLowerCase();
    const cleanPass = String(req.body?.password || '');

    if (!EMAIL_REGEX.test(cleanEmail) || !cleanPass) {
      return res.status(400).json({ error: 'Please enter a valid email address and password.' });
    }

    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
    if (!user) {
      return res.status(401).json({ error: 'Invalid email or password.' });
    }
    if (!user.password_hash) {
      return res.status(400).json({
        error: `This email uses ${user.auth_provider || 'OAuth'} sign-in. Please continue with ${user.auth_provider || 'Google'}.`
      });
    }
    if (!verifyPassword(cleanPass, user.password_hash)) {
      return res.status(401).json({ error: 'Invalid email or password.' });
    }
    if (!user.email_verified) {
      return res.status(403).json({
        requiresVerification: true,
        email: cleanEmail,
        error: 'Please verify your email address with the 6-digit code sent to your inbox.'
      });
    }

    res.json({ token: signUserToken(user), user: sanitizeUser(user) });
  } catch (err) {
    console.error('Login error:', err);
    res.status(500).json({ error: 'Login failed' });
  }
});

// Real Forgot / Reset Password via Email OTP
router.post('/forgot-password', async (req, res) => {
  try {
    const cleanEmail = String(req.body?.email || '').trim().toLowerCase();
    if (!EMAIL_REGEX.test(cleanEmail)) {
      return res.status(400).json({ error: 'Enter a valid email address.' });
    }
    if (!isSmtpConfigured()) {
      return res.status(503).json({
        error: 'Email password reset requires SMTP_USER & SMTP_PASS (Gmail App Password) in backend/.env.'
      });
    }
    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
    if (!user) {
      return res.status(404).json({ error: 'No account found for that email address.' });
    }
    const otp = generateOtp();
    const expiresAt = new Date(Date.now() + 10 * 60 * 1000).toISOString();
    db.prepare('UPDATE users SET verification_code = ?, verification_expires_at = ? WHERE id = ?').run(
      otp,
      expiresAt,
      user.id
    );
    await sendPasswordResetEmail(cleanEmail, user.full_name, otp);
    res.json({ ok: true, message: `Password reset code sent to ${cleanEmail}.` });
  } catch (err) {
    res.status(500).json({ error: err.message || 'Failed to send reset email' });
  }
});

router.post('/reset-password', (req, res) => {
  try {
    const cleanEmail = String(req.body?.email || '').trim().toLowerCase();
    const code = String(req.body?.code || '').trim();
    const newPassword = String(req.body?.newPassword || '');
    if (newPassword.length < 6) {
      return res.status(400).json({ error: 'New password must be at least 6 characters.' });
    }
    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(cleanEmail);
    if (!user || user.verification_code !== code) {
      return res.status(400).json({ error: 'Invalid reset code.' });
    }
    if (user.verification_expires_at && new Date(user.verification_expires_at).getTime() < Date.now()) {
      return res.status(400).json({ error: 'Reset code expired.' });
    }
    db.prepare(`
      UPDATE users
      SET password_hash = ?, email_verified = 1, verification_code = NULL, verification_expires_at = NULL
      WHERE id = ?
    `).run(hashPassword(newPassword), user.id);
    res.json({ ok: true, message: 'Password updated. You can now sign in.' });
  } catch (err) {
    res.status(500).json({ error: 'Failed to reset password' });
  }
});

// Real Google OAuth 2.0
router.get('/google', (req, res) => {
  if (!isGoogleConfigured()) {
    return res.status(503).json({
      error: 'Google OAuth is not configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to backend/.env.'
    });
  }
  const state = signPayload({ provider: 'google', nonce: crypto.randomBytes(8).toString('hex') }, 10 * 60 * 1000);
  const redirectUri = process.env.GOOGLE_REDIRECT_URI || 'http://localhost:5000/api/auth/google/callback';
  const params = new URLSearchParams({
    client_id: process.env.GOOGLE_CLIENT_ID,
    redirect_uri: redirectUri,
    response_type: 'code',
    scope: 'openid email profile',
    access_type: 'offline',
    prompt: 'select_account',
    state
  });
  res.redirect(`https://accounts.google.com/o/oauth2/v2/auth?${params.toString()}`);
});

router.get('/google/callback', async (req, res) => {
  try {
    const { code, state, error } = req.query;
    if (error) {
      return res.redirect(`${FRONTEND_URL}/?auth_error=${encodeURIComponent(String(error))}`);
    }
    const decodedState = verifySignedPayload(String(state || ''));
    if (!code || !decodedState || decodedState.provider !== 'google') {
      return res.redirect(`${FRONTEND_URL}/?auth_error=${encodeURIComponent('Invalid Google OAuth state')}`);
    }

    const redirectUri = process.env.GOOGLE_REDIRECT_URI || 'http://localhost:5000/api/auth/google/callback';
    const tokenRes = await fetch('https://oauth2.googleapis.com/token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({
        code: String(code),
        client_id: process.env.GOOGLE_CLIENT_ID,
        client_secret: process.env.GOOGLE_CLIENT_SECRET,
        redirect_uri: redirectUri,
        grant_type: 'authorization_code'
      })
    });
    const tokenJson = await tokenRes.json();
    if (!tokenRes.ok || !tokenJson.access_token) {
      throw new Error(tokenJson.error_description || 'Google token exchange failed');
    }

    const profileRes = await fetch('https://www.googleapis.com/oauth2/v2/userinfo', {
      headers: { Authorization: `Bearer ${tokenJson.access_token}` }
    });
    const profile = await profileRes.json();
    if (!profile.email) {
      throw new Error('Google did not return a verified email address');
    }

    const user = upsertOAuthUser({
      email: profile.email,
      fullName: profile.name || profile.given_name || profile.email.split('@')[0],
      provider: 'google',
      avatarUrl: profile.picture || ''
    });

    const appToken = signUserToken(user);
    res.redirect(`${FRONTEND_URL}/?auth_token=${encodeURIComponent(appToken)}`);
  } catch (err) {
    console.error('Google OAuth callback error:', err);
    res.redirect(`${FRONTEND_URL}/?auth_error=${encodeURIComponent(err.message || 'Google sign-in failed')}`);
  }
});

// Real GitHub OAuth
router.get('/github', (req, res) => {
  if (!isGithubConfigured()) {
    return res.status(503).json({
      error: 'GitHub OAuth is not configured. Add GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET to backend/.env.'
    });
  }
  const state = signPayload({ provider: 'github', nonce: crypto.randomBytes(8).toString('hex') }, 10 * 60 * 1000);
  const redirectUri = process.env.GITHUB_REDIRECT_URI || 'http://localhost:5000/api/auth/github/callback';
  const params = new URLSearchParams({
    client_id: process.env.GITHUB_CLIENT_ID,
    redirect_uri: redirectUri,
    scope: 'read:user user:email',
    state
  });
  res.redirect(`https://github.com/login/oauth/authorize?${params.toString()}`);
});

router.get('/github/callback', async (req, res) => {
  try {
    const { code, state, error } = req.query;
    if (error) {
      return res.redirect(`${FRONTEND_URL}/?auth_error=${encodeURIComponent(String(error))}`);
    }
    const decodedState = verifySignedPayload(String(state || ''));
    if (!code || !decodedState || decodedState.provider !== 'github') {
      return res.redirect(`${FRONTEND_URL}/?auth_error=${encodeURIComponent('Invalid GitHub OAuth state')}`);
    }

    const redirectUri = process.env.GITHUB_REDIRECT_URI || 'http://localhost:5000/api/auth/github/callback';
    const tokenRes = await fetch('https://github.com/login/oauth/access_token', {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        client_id: process.env.GITHUB_CLIENT_ID,
        client_secret: process.env.GITHUB_CLIENT_SECRET,
        code: String(code),
        redirect_uri: redirectUri
      })
    });
    const tokenJson = await tokenRes.json();
    if (!tokenRes.ok || !tokenJson.access_token) {
      throw new Error(tokenJson.error_description || 'GitHub token exchange failed');
    }

    const [profileRes, emailsRes] = await Promise.all([
      fetch('https://api.github.com/user', {
        headers: {
          Authorization: `Bearer ${tokenJson.access_token}`,
          'User-Agent': 'PrintTrace-AI'
        }
      }),
      fetch('https://api.github.com/user/emails', {
        headers: {
          Authorization: `Bearer ${tokenJson.access_token}`,
          'User-Agent': 'PrintTrace-AI'
        }
      })
    ]);

    const profile = await profileRes.json();
    const emails = await emailsRes.json();
    const primaryEmailObj = Array.isArray(emails)
      ? emails.find((e) => e.primary && e.verified) || emails.find((e) => e.verified) || emails[0]
      : null;
    const email = profile.email || primaryEmailObj?.email;
    if (!email) {
      throw new Error('GitHub did not return an email address');
    }

    const user = upsertOAuthUser({
      email,
      fullName: profile.name || profile.login,
      provider: 'github',
      avatarUrl: profile.avatar_url || ''
    });

    const appToken = signUserToken(user);
    res.redirect(`${FRONTEND_URL}/?auth_token=${encodeURIComponent(appToken)}`);
  } catch (err) {
    console.error('GitHub OAuth callback error:', err);
    res.redirect(`${FRONTEND_URL}/?auth_error=${encodeURIComponent(err.message || 'GitHub sign-in failed')}`);
  }
});

router.get('/me', (req, res) => {
  try {
    const header = req.headers.authorization || '';
    const token = header.startsWith('Bearer ') ? header.slice(7) : '';
    const decoded = verifySignedPayload(token);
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

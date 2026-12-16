require('dotenv').config();
const express = require('express');
const cors = require('cors');
const morgan = require('morgan');
const path = require('path');

// Initialize SQLite DB & seed data on startup
require('./db/database');

const { router: authRoutes } = require('./routes/auth');
const dashboardRoutes = require('./routes/dashboard');
const analyzeRoutes = require('./routes/analyze');
const batchesRoutes = require('./routes/batches');
const analyticsRoutes = require('./routes/analytics');
const settingsRoutes = require('./routes/settings');

const app = express();
const PORT = process.env.PORT || 5000;

app.use(cors());
app.use(express.json({ limit: '5mb' }));
app.use(morgan('dev'));

// Serve uploaded fabric photos and generated sample defect images
app.use('/uploads', express.static(path.join(__dirname, '../uploads')));

app.get('/api/health', (req, res) => {
  res.json({
    status: 'ok',
    service: 'PrintTrace AI Backend',
    database: 'sqlite (PostgreSQL schema ready)',
    aiEngine: 'embedded-sharp-cv (FastAPI optional)'
  });
});

app.use('/api/auth', authRoutes);
app.use('/api/dashboard', dashboardRoutes);
app.use('/api/analyze', analyzeRoutes);
app.use('/api/batches', batchesRoutes);
app.use('/api/analytics', analyticsRoutes);
app.use('/api/settings', settingsRoutes);

app.use((err, req, res, next) => {
  console.error(err);
  res.status(400).json({ error: err.message || 'Bad request' });
});

app.listen(PORT, () => {
  console.log(`PrintTrace AI Backend listening on http://localhost:${PORT}`);
});

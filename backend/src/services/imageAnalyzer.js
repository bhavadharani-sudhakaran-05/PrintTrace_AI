const fs = require('fs');
const path = require('path');
const sharp = require('sharp');

/**
 * Module 2: Print Defect Detection
 * 1. Calls external Python FastAPI Non-ML OpenCV + NumPy service if AI_SERVICE_URL is reachable.
 * 2. Otherwise runs embedded Node.js Sharp pixel-level CV feature extraction & classifier.
 */

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || 'http://localhost:8000';

async function tryPythonAiService(imagePath, productionParams) {
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 1200);
    const healthRes = await fetch(`${AI_SERVICE_URL}/health`, { signal: controller.signal });
    clearTimeout(timeout);
    if (!healthRes.ok) {
      return { status: 'unavailable', reason: `Python FastAPI health returned HTTP ${healthRes.status}` };
    }

    const fileBuffer = fs.readFileSync(imagePath);
    const formData = new FormData();
    formData.append('file', new Blob([fileBuffer]), path.basename(imagePath));
    formData.append('params', JSON.stringify(productionParams));

    const res = await fetch(`${AI_SERVICE_URL}/analyze`, {
      method: 'POST',
      body: formData
    });
    if (res.status === 400 || res.status === 422) {
      const errBody = await res.json().catch(() => ({}));
      const msg = typeof errBody.detail === 'string' ? errBody.detail : 'Invalid image or production parameters';
      return { status: 'validation_error', httpStatus: res.status, message: msg };
    }
    if (!res.ok) {
      return { status: 'unavailable', reason: `Python FastAPI /analyze returned HTTP ${res.status}` };
    }
    const data = await res.json();
    return { status: 'ok', result: { ...data, fallbackUsed: false, fallbackReason: null, engine: 'python-fastapi-opencv' } };
  } catch (err) {
    const reason = err?.name === 'AbortError'
      ? `Python OpenCV service timed out at ${AI_SERVICE_URL}`
      : `Python OpenCV service unreachable at ${AI_SERVICE_URL}`;
    return { status: 'unavailable', reason };
  }
}

async function analyzePixelsWithSharp(imagePath, productionParams = {}, fallbackReason = null) {
  const size = 256;
  let meta;
  let data;
  try {
    const decoded = await sharp(imagePath)
      .removeAlpha()
      .resize(size, size, { fit: 'fill' })
      .raw()
      .toBuffer({ resolveWithObject: true });
    data = decoded.data;
    meta = await sharp(imagePath).metadata();
  } catch (err) {
    const bad = new Error(`Invalid or corrupted image file: ${err.message}`);
    bad.statusCode = 400;
    throw bad;
  }
  if ((meta.width || 0) < 128 || (meta.height || 0) < 128) {
    const small = new Error(`Image resolution ${meta.width || 0}x${meta.height || 0} is below minimum 128x128.`);
    small.statusCode = 400;
    throw small;
  }

  const totalPixels = size * size;
  const lum = new Float32Array(totalPixels);
  const sat = new Float32Array(totalPixels);
  const rArr = new Float32Array(totalPixels);
  const gArr = new Float32Array(totalPixels);
  const bArr = new Float32Array(totalPixels);

  let sumSat = 0;
  let sumLum = 0;

  for (let i = 0; i < totalPixels; i++) {
    const r = data[i * 3];
    const g = data[i * 3 + 1];
    const b = data[i * 3 + 2];
    rArr[i] = r;
    gArr[i] = g;
    bArr[i] = b;
    const l = 0.299 * r + 0.587 * g + 0.114 * b;
    const mx = Math.max(r, g, b);
    const mn = Math.min(r, g, b);
    const s = mx === 0 ? 0 : ((mx - mn) / mx) * 100;
    lum[i] = l;
    sat[i] = s;
    sumLum += l;
    sumSat += s;
  }

  const meanLum = sumLum / totalPixels;
  const meanSat = sumSat / totalPixels;

  let lumVar = 0;
  for (let i = 0; i < totalPixels; i++) {
    const d = lum[i] - meanLum;
    lumVar += d * d;
  }
  const lumStd = Math.sqrt(lumVar / totalPixels);

  const grid = 8;
  const tileSize = size / grid;
  const tileMeans = new Float32Array(grid * grid);
  const tileAnomaly = new Float32Array(grid * grid);

  let interiorCrackPixels = 0;
  let sharpBoundaryPixels = 0;
  let softBleedPixels = 0;
  let pinholeClusterPixels = 0;
  let brightInteriorPixels = 0;

  const offsets = [
    [-4, -4], [0, -4], [4, -4],
    [-4, 0],           [4, 0],
    [-4, 4],  [0, 4],  [4, 4],
    [-3, -3], [3, -3], [-3, 3], [3, 3]
  ];

  for (let y = 4; y < size - 4; y++) {
    for (let x = 4; x < size - 4; x++) {
      const idx = y * size + x;
      const c = lum[idx];
      const u = lum[(y - 1) * size + x];
      const d = lum[(y + 1) * size + x];
      const l = lum[y * size + (x - 1)];
      const r = lum[y * size + (x + 1)];

      const laplacian = Math.abs(4 * c - u - d - l - r);

      const colorGrad =
        Math.abs(rArr[y * size + (x + 2)] - rArr[y * size + (x - 2)]) +
        Math.abs(gArr[y * size + (x + 2)] - gArr[y * size + (x - 2)]) +
        Math.abs(bArr[y * size + (x + 2)] - bArr[y * size + (x - 2)]);

      let outerSum = 0;
      let outerBrightCount = 0;
      for (let k = 0; k < offsets.length; k++) {
        const val = lum[(y + offsets[k][1]) * size + (x + offsets[k][0])];
        outerSum += val;
        if (val > 145) outerBrightCount++;
      }
      const outerAvg = outerSum / offsets.length;

      const tileIdx = Math.floor(y / tileSize) * grid + Math.floor(x / tileSize);

      if (outerAvg > 145) brightInteriorPixels++;

      if (laplacian > 85) {
        sharpBoundaryPixels++;
        const darkLineNeighbors =
          (lum[(y - 2) * size + x] < outerAvg - 35 ? 1 : 0) +
          (lum[(y + 2) * size + x] < outerAvg - 35 ? 1 : 0) +
          (lum[y * size + (x - 2)] < outerAvg - 35 ? 1 : 0) +
          (lum[y * size + (x + 2)] < outerAvg - 35 ? 1 : 0);
        if (outerBrightCount >= 8 && outerBrightCount <= 10 && darkLineNeighbors >= 2 && c < outerAvg - 45) {
          interiorCrackPixels++;
          tileAnomaly[tileIdx] += 4.5;
        }
      }

      if (outerBrightCount >= 10 && c < outerAvg - 50 && laplacian < 220) {
        const darkLineDist3 =
          (lum[(y - 3) * size + x] < outerAvg - 35 ? 1 : 0) +
          (lum[(y + 3) * size + x] < outerAvg - 35 ? 1 : 0) +
          (lum[y * size + (x - 3)] < outerAvg - 35 ? 1 : 0) +
          (lum[y * size + (x + 3)] < outerAvg - 35 ? 1 : 0);
        if (darkLineDist3 <= 1) {
          pinholeClusterPixels++;
          tileAnomaly[tileIdx] += 5.0;
        } else {
          // Linear fissure continuing on >=2 sides at radius 3 -> Cracking
          interiorCrackPixels++;
          tileAnomaly[tileIdx] += 4.5;
        }
      }

      if (colorGrad > 6 && colorGrad < 110 && laplacian < 20 && sat[idx] > 35) {
        softBleedPixels++;
        tileAnomaly[tileIdx] += 1.8;
      }
    }
  }

  for (let ty = 0; ty < grid; ty++) {
    for (let tx = 0; tx < grid; tx++) {
      let sum = 0;
      for (let y = ty * tileSize; y < (ty + 1) * tileSize; y++) {
        for (let x = tx * tileSize; x < (tx + 1) * tileSize; x++) {
          sum += lum[y * size + x];
        }
      }
      tileMeans[ty * grid + tx] = sum / (tileSize * tileSize);
    }
  }

  let smoothTileDiffSum = 0;
  let pairCount = 0;
  for (let ty = 0; ty < grid; ty++) {
    for (let tx = 0; tx < grid; tx++) {
      const m = tileMeans[ty * grid + tx];
      if (tx + 1 < grid) {
        smoothTileDiffSum += Math.abs(m - tileMeans[ty * grid + (tx + 1)]);
        pairCount++;
      }
      if (ty + 1 < grid) {
        smoothTileDiffSum += Math.abs(m - tileMeans[(ty + 1) * grid + tx]);
        pairCount++;
      }
    }
  }
  const avgTileStep = smoothTileDiffSum / pairCount;

  const interiorTotal = (size - 8) * (size - 8);
  const crackRatio = (interiorCrackPixels / Math.max(1, brightInteriorPixels)) * 100;
  const pinholeRatio = (pinholeClusterPixels / Math.max(1, brightInteriorPixels)) * 100;
  const bleedRatio = (softBleedPixels / interiorTotal) * 100;
  const sharpRatio = (sharpBoundaryPixels / interiorTotal) * 100;

  const lowEdgeFactor = Math.max(0.15, 1.35 - sharpRatio * 0.45);
  let unevenScore = Math.min(96, avgTileStep * 2.3 * lowEdgeFactor);
  let crackScore = Math.min(97, crackRatio * 15.0);
  let pinholeScore = Math.min(97, pinholeRatio * 24.0);
  // Bleeding has soft blurry edges (low sharp edge density); dampen bleedScore on crisp/textured edges
  const blurEdgeFactor = Math.max(0.2, Math.min(1.0, 1.15 - sharpRatio * 0.08));
  let bleedScore = Math.min(97, bleedRatio * 3.8 * blurEdgeFactor);
  let fadeScore = Math.min(97, Math.max(0, (38 - meanSat) * 2.1) + Math.max(0, (32 - lumStd) * 1.8));

  if (pinholeClusterPixels > interiorCrackPixels * 1.15 && pinholeScore > 30) {
    pinholeScore = Math.min(97, pinholeScore + 18);
  } else if (interiorCrackPixels > pinholeClusterPixels && crackScore > 28) {
    crackScore = Math.min(97, crackScore + 14);
  }

  const temp = Number(productionParams.temperature_c ?? 165);
  const curing = Number(productionParams.curing_time_sec ?? 90);
  const pressure = Number(productionParams.printing_pressure_bar ?? 2.5);

  if (temp < 163 || curing < 75) crackScore += 6;
  if (pressure > 3.1) bleedScore += 6;
  if (temp > 184 || curing > 120) fadeScore += 6;
  if (pressure < 2.0) unevenScore += 6;

  const scores = [
    { type: 'Cracking', score: crackScore },
    { type: 'Bleeding', score: bleedScore },
    { type: 'Fading', score: fadeScore },
    { type: 'Pinholes', score: pinholeScore },
    { type: 'Uneven Coverage', score: unevenScore }
  ].sort((a, b) => b.score - a.score);

  const top = scores[0];
  const second = scores[1];
  const margin = Number(Math.max(0, top.score - second.score).toFixed(1));
  const isBlankOrFlat = lumStd < 4.5 && meanSat < 10.0 && sharpRatio < 0.25;
  const isBorderline = (top.score >= 27 && top.score < 35) || (top.score >= 32 && top.score < 42 && margin < 3.5);
  const isClean = !isBlankOrFlat && !isBorderline && top.score < 27;

  let defectType;
  let defectDetected;
  let severity;
  let confidencePct;
  let uncertainReason = null;

  if (isBlankOrFlat || isBorderline) {
    defectType = 'Uncertain';
    defectDetected = false;
    severity = 'Uncertain';
    confidencePct = Number(Math.min(68, Math.max(45, 50 + margin * 2)).toFixed(1));
    uncertainReason = isBlankOrFlat
      ? 'Uniform/low-contrast frame detected in Sharp fallback; verify that a printed region is visible.'
      : `Borderline Sharp fallback score (${top.score.toFixed(1)}, margin=${margin}); verify via Python OpenCV or manual check.`;
  } else if (isClean) {
    defectType = 'No Defect';
    defectDetected = false;
    severity = 'None';
    confidencePct = Number(Math.min(96.0, 80 + (32 - top.score) * 0.45).toFixed(1));
  } else {
    defectType = top.type;
    defectDetected = true;
    severity = top.score >= 85 ? 'Critical' : top.score >= 70 ? 'High' : top.score >= 50 ? 'Medium' : 'Low';
    confidencePct = Number(Math.min(94.0, Math.max(58.0, 54 + top.score * 0.34 + margin * 0.16)).toFixed(1));
  }

  let maxTileVal = -1;
  let peakTx = 3;
  let peakTy = 3;
  for (let ty = 1; ty < grid - 1; ty++) {
    for (let tx = 1; tx < grid - 1; tx++) {
      const val = tileAnomaly[ty * grid + tx];
      if (val > maxTileVal) {
        maxTileVal = val;
        peakTx = tx;
        peakTy = ty;
      }
    }
  }

  const bbox_x = defectDetected || isBorderline ? Math.max(10, Math.min(50, peakTx * 12.5 - 12)) : 0;
  const bbox_y = defectDetected || isBorderline ? Math.max(10, Math.min(48, peakTy * 12.5 - 12)) : 0;
  const bbox_w = defectDetected || isBorderline ? 44 : 0;
  const bbox_h = defectDetected || isBorderline ? 48 : 0;

  return {
    defectDetected,
    defectType,
    confidencePct,
    severity,
    bbox: { x: bbox_x, y: bbox_y, w: bbox_w, h: bbox_h },
    secondaryDefects: [],
    cvMetrics: {
      crackScore: Number(crackScore.toFixed(1)),
      bleedScore: Number(bleedScore.toFixed(1)),
      fadeScore: Number(fadeScore.toFixed(1)),
      pinholeScore: Number(pinholeScore.toFixed(1)),
      unevenScore: Number(unevenScore.toFixed(1)),
      meanSaturation: Number(meanSat.toFixed(1)),
      contrastStd: Number(lumStd.toFixed(1)),
      edgeDensityPct: Number(sharpRatio.toFixed(2)),
      printedAreaPct: null,
      defectAreaPct: null,
      secondaryDefectBoxes: [],
      secondaryDefects: [],
      fallbackUsed: true,
      fallbackStatus: 'degraded_sharp_fallback',
      fallbackReason: fallbackReason || 'Python OpenCV FastAPI service unavailable',
      scoreType: 'node_sharp_heuristic_fallback',
      calibrationStatus: 'uncalibrated_fallback',
      calibrationNote: 'Evaluated using basic Node Sharp fallback heuristic while FastAPI OpenCV was unavailable.',
      signalMargin: margin,
      uncertainReason
    },
    fallbackUsed: true,
    fallbackReason: fallbackReason || 'Python OpenCV FastAPI service unavailable',
    engine: 'node-sharp-cv-fallback'
  };
}

async function analyzeFabricImage(imagePath, productionParams = {}) {
  const pythonOutcome = await tryPythonAiService(imagePath, productionParams);
  if (pythonOutcome.status === 'ok') return pythonOutcome.result;
  if (pythonOutcome.status === 'validation_error') {
    const err = new Error(pythonOutcome.message);
    err.statusCode = pythonOutcome.httpStatus;
    throw err;
  }
  return analyzePixelsWithSharp(imagePath, productionParams, pythonOutcome.reason);
}

module.exports = { analyzeFabricImage };

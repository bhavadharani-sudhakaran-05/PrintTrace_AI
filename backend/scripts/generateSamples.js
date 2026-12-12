/**
 * Generates realistic synthetic textile print sample images (Cracking, Bleeding, Fading, Pinholes, Uneven Coverage, Clean)
 * in backend/uploads/samples/ using Sharp so the app comes with real inspectable fabric images.
 */
const fs = require('fs');
const path = require('path');
const sharp = require('sharp');

const samplesDir = path.join(__dirname, '../uploads/samples');
if (!fs.existsSync(samplesDir)) {
  fs.mkdirSync(samplesDir, { recursive: true });
}

function buildSampleSvg(type) {
  const w = 640;
  const h = 440;

  // Base woven indigo denim/cotton textile pattern
  const weavePattern = `
    <defs>
      <pattern id="weave" width="8" height="8" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill="#1e2a4a"/>
        <path d="M0 2H8 M0 6H8" stroke="#253459" stroke-width="1.5"/>
        <path d="M2 0V8 M6 0V8" stroke="#18223d" stroke-width="1.2"/>
      </pattern>
      <filter id="bleedBlur" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="8" />
      </filter>
      <radialGradient id="unevenGrad" cx="35%" cy="45%" r="60%">
        <stop offset="0%" stop-color="#f3ead8" stop-opacity="0.95"/>
        <stop offset="55%" stop-color="#f3ead8" stop-opacity="0.35"/>
        <stop offset="100%" stop-color="#1e2a4a" stop-opacity="0.85"/>
      </radialGradient>
    </defs>
    <rect width="${w}" height="${h}" fill="url(#weave)"/>
  `;

  // Floral / geometric textile print motifs
  const motifs = `
    <g fill="#f2ead9" opacity="0.92">
      <ellipse cx="120" cy="110" rx="52" ry="22" transform="rotate(-25 120 110)"/>
      <ellipse cx="120" cy="110" rx="52" ry="22" transform="rotate(35 120 110)"/>
      <ellipse cx="120" cy="110" rx="52" ry="22" transform="rotate(95 120 110)"/>
      <ellipse cx="520" cy="340" rx="56" ry="24" transform="rotate(-15 520 340)"/>
      <ellipse cx="520" cy="340" rx="56" ry="24" transform="rotate(45 520 340)"/>
      <ellipse cx="520" cy="340" rx="56" ry="24" transform="rotate(105 520 340)"/>
      <ellipse cx="140" cy="350" rx="44" ry="18" transform="rotate(20 140 350)"/>
      <ellipse cx="140" cy="350" rx="44" ry="18" transform="rotate(80 140 350)"/>
    </g>
  `;

  if (type === 'cracking') {
    // Center print medallion with realistic dark jagged stress cracks through the cream ink
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
      ${weavePattern}
      ${motifs}
      <g transform="translate(320,220)">
        <ellipse cx="0" cy="-42" rx="44" ry="58" fill="#efe6d5" transform="rotate(-15)"/>
        <ellipse cx="45" cy="18" rx="42" ry="54" fill="#e8decb" transform="rotate(40)"/>
        <ellipse cx="-42" cy="24" rx="40" ry="52" fill="#ebe1ce" transform="rotate(-45)"/>
        <circle cx="0" cy="0" r="68" fill="#efe6d5"/>
        <!-- Jagged curing cracks exposing dark fabric beneath -->
        <path d="M-55 -20 L-22 -8 L-5 -42 L14 -12 L52 -28" stroke="#18213a" stroke-width="5.5" fill="none" stroke-linecap="round"/>
        <path d="M-48 18 L-16 6 L4 35 L32 10 L58 26" stroke="#18213a" stroke-width="6" fill="none" stroke-linecap="round"/>
        <path d="M-12 -58 L-4 -18 L-26 12 L-10 54" stroke="#18213a" stroke-width="5" fill="none" stroke-linecap="round"/>
        <path d="M18 -46 L8 -4 L28 24 L15 58" stroke="#18213a" stroke-width="4.5" fill="none" stroke-linecap="round"/>
        <path d="M-38 -36 L-8 -22 L18 -34 M-32 42 L0 18 L40 44" stroke="#263457" stroke-width="3.5" fill="none"/>
      </g>
    </svg>`;
  }

  if (type === 'bleeding') {
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
      ${weavePattern}
      <g filter="url(#bleedBlur)">
        <circle cx="290" cy="215" r="88" fill="#ec4899" opacity="0.68"/>
        <circle cx="355" cy="225" r="76" fill="#38bdf8" opacity="0.62"/>
        <ellipse cx="220" cy="175" rx="68" ry="38" fill="#f43f5e" opacity="0.58"/>
      </g>
      <circle cx="290" cy="215" r="62" fill="#db2777" opacity="0.9"/>
      <circle cx="355" cy="225" r="52" fill="#0284c7" opacity="0.88"/>
      <circle cx="150" cy="110" r="34" fill="#fb7185" filter="url(#bleedBlur)" opacity="0.6"/>
      <circle cx="150" cy="110" r="24" fill="#e11d48" opacity="0.9"/>
    </svg>`;
  }

  if (type === 'fading') {
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
      <rect width="${w}" height="${h}" fill="#5b6478"/>
      <g opacity="0.48" fill="#cbd5e1">
        <circle cx="320" cy="220" r="95"/>
        <ellipse cx="180" cy="140" rx="70" ry="32" transform="rotate(-20 180 140)"/>
        <ellipse cx="460" cy="310" rx="75" ry="35" transform="rotate(25 460 310)"/>
      </g>
      <rect width="${w}" height="${h}" fill="#94a3b8" opacity="0.32"/>
    </svg>`;
  }

  if (type === 'pinholes') {
    let holes = '';
    for (let i = 0; i < 95; i++) {
      const cx = 190 + ((i * 53) % 260);
      const cy = 105 + ((i * 37) % 220);
      const r = 2.2 + (i % 3);
      holes += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="#141c33"/>`;
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
      ${weavePattern}
      ${motifs}
      <rect x="170" y="90" width="300" height="260" rx="28" fill="#f3ead8"/>
      ${holes}
    </svg>`;
  }

  if (type === 'uneven') {
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
      ${weavePattern}
      <rect x="110" y="75" width="420" height="290" rx="24" fill="url(#unevenGrad)"/>
      <rect x="330" y="120" width="170" height="190" fill="#1e2a4a" opacity="0.65"/>
      <rect x="140" y="100" width="120" height="220" fill="#f5efe2" opacity="0.72"/>
    </svg>`;
  }

  // Clean high-quality print
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">
    ${weavePattern}
    ${motifs}
    <g transform="translate(320,220)">
      <ellipse cx="0" cy="-42" rx="44" ry="58" fill="#f5efe2" transform="rotate(-15)"/>
      <ellipse cx="45" cy="18" rx="42" ry="54" fill="#f5efe2" transform="rotate(40)"/>
      <ellipse cx="-42" cy="24" rx="40" ry="52" fill="#f5efe2" transform="rotate(-45)"/>
      <circle cx="0" cy="0" r="64" fill="#f5efe2"/>
      <circle cx="0" cy="0" r="18" fill="#6d28d9"/>
    </g>
  </svg>`;
}

async function generateAllSamples() {
  const types = [
    { key: 'cracking', file: 'sample-cracking.png' },
    { key: 'bleeding', file: 'sample-bleeding.png' },
    { key: 'fading', file: 'sample-fading.png' },
    { key: 'pinholes', file: 'sample-pinholes.png' },
    { key: 'uneven', file: 'sample-uneven.png' },
    { key: 'clean', file: 'sample-clean.png' }
  ];

  for (const t of types) {
    const outPath = path.join(samplesDir, t.file);
    if (t.key === 'cracking' && fs.existsSync(outPath)) {
      console.log(`Keeping existing photorealistic ${outPath}`);
      continue;
    }
    const svg = buildSampleSvg(t.key);
    await sharp(Buffer.from(svg)).png().toFile(outPath);
    console.log(`Generated ${outPath}`);
  }
}

if (require.main === module) {
  generateAllSamples().catch((err) => {
    console.error(err);
    process.exit(1);
  });
}

module.exports = { generateAllSamples };

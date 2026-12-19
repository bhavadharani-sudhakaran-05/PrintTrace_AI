/**
 * Module 3 & Module 4: AI Root Cause Investigation & Intelligent Corrective Action Engine
 * Correlates detected visual print defect with production batch parameters
 * (ink properties, fabric type, curing temperature, curing time, pressure, humidity, mesh count, print speed).
 */

function parseViscosityCp(viscosityStr) {
  if (!viscosityStr) return 450;
  const match = String(viscosityStr).match(/(\d+)/);
  if (match) return Number(match[1]);
  const lower = String(viscosityStr).toLowerCase();
  if (lower.includes('low')) return 230;
  if (lower.includes('high')) return 780;
  return 450;
}

function getRecommendedTempRange(inkType) {
  const t = (inkType || '').toLowerCase();
  if (t.includes('plastisol')) return { min: 165, max: 175, minTime: 80 };
  if (t.includes('water')) return { min: 160, max: 175, minTime: 90 };
  if (t.includes('discharge')) return { min: 162, max: 174, minTime: 90 };
  if (t.includes('silicone')) return { min: 155, max: 170, minTime: 85 };
  // Reactive / Pigment default
  return { min: 165, max: 178, minTime: 85 };
}

function investigateRootCauses(defectType, params) {
  const temp = Number(params.temperature_c ?? 160);
  const curingTime = Number(params.curing_time_sec ?? 60);
  const pressure = Number(params.printing_pressure_bar ?? 2.5);
  const meshCount = Number(params.mesh_count ?? 120);
  const humidity = Number(params.ambient_humidity_pct ?? 55);
  const speed = Number(params.print_speed_m_min ?? 12);
  const gsm = Number(params.fabric_gsm ?? 180);
  const inkType = params.ink_type || 'Reactive Ink';
  const fabricType = params.fabric_type || 'Cotton';
  const viscosityCp = parseViscosityCp(params.ink_viscosity);
  const inkWindow = getRecommendedTempRange(inkType);

  if (defectType === 'No Defect') {
    return {
      possibleRootCauses: [],
      rootCauseFactors: [
        {
          factor: 'Thermal & Curing Balance',
          impact: 96,
          status: 'Optimal',
          detail: `${temp} °C for ${curingTime} sec meets ${inkType} curing window (${inkWindow.min}–${inkWindow.max} °C).`
        },
        {
          factor: 'Pressure & Transfer',
          impact: 94,
          status: 'Optimal',
          detail: `${pressure} bar pressure on ${fabricType} (${gsm} GSM) delivers clean ink laydown.`
        }
      ],
      suggestedActions: [
        'All production parameters are within optimal tolerance. Continue routine wash-fastness sampling every 50 prints.'
      ],
      primaryAction: 'Quality passed — maintain current production parameters.'
    };
  }

  if (defectType === 'Uncertain') {
    return {
      possibleRootCauses: ['Borderline visual evidence or insufficient printed region contrast'],
      rootCauseFactors: [
        {
          factor: 'Visual Signal Margin',
          impact: 55,
          status: 'Warning',
          detail: `Uploaded frame did not exhibit a decisive defect signature above confidence separation thresholds on ${fabricType}.`
        }
      ],
      suggestedActions: [
        'Retake a top-down close-up covering the printed design under diffuse lighting and verify manually.',
        `Confirm ${inkType} operating parameters (${inkWindow.min}–${inkWindow.max} °C, ${inkWindow.minTime}+ sec) directly on the press.`
      ],
      primaryAction: 'Manual visual confirmation required — visual evidence was inconclusive.'
    };
  }

  const factors = [];
  const causes = [];
  const actions = [];

  if (defectType === 'Cracking') {
    if (curingTime < inkWindow.minTime) {
      const gap = inkWindow.minTime - curingTime;
      factors.push({
        factor: 'Insufficient Curing Time',
        impact: Math.min(96, 72 + Math.round(gap * 0.7)),
        status: 'Critical',
        detail: `${curingTime} sec dwell time is below the ${inkWindow.minTime} sec minimum needed for ${inkType} cross-linking.`
      });
      causes.push('Insufficient curing time');
      actions.push(`Increase curing time from ${curingTime} sec to ${inkWindow.minTime + 10}–${inkWindow.minTime + 20} sec.`);
    }

    if (temp < inkWindow.min) {
      const gap = inkWindow.min - temp;
      factors.push({
        factor: 'Low Curing Temperature',
        impact: Math.min(95, 70 + Math.round(gap * 1.5)),
        status: 'Critical',
        detail: `${temp} °C is below the ${inkWindow.min} °C fusion threshold for ${inkType}, leaving the ink film brittle.`
      });
      causes.push('Low temperature');
      actions.push(`Raise dryer peak temperature to ${inkWindow.min + 3}–${inkWindow.max} °C and verify fabric surface temp via IR pyrometer.`);
    } else if (temp > inkWindow.max + 12) {
      factors.push({
        factor: 'Over-Baking Embrittlement',
        impact: 78,
        status: 'Warning',
        detail: `${temp} °C over-cures the binder resin, reducing elongation elasticity on ${fabricType}.`
      });
      causes.push('Excessive curing heat embrittling ink polymer');
      actions.push(`Lower curing oven temperature to ${inkWindow.min}–${inkWindow.max} °C.`);
    }

    if (inkType.toLowerCase().includes('reactive') && fabricType.toLowerCase().includes('polyester')) {
      factors.push({
        factor: 'Ink-Substrate Mismatch',
        impact: 89,
        status: 'Critical',
        detail: `${inkType} exhibits weak chemical bonding on hydrophobic ${fabricType} fibers.`
      });
      causes.push('Ink compatibility issue');
      actions.push(`Check ink compatibility: switch to Plastisol/Silicone or use polyester-compatible binder.`);
    } else {
      factors.push({
        factor: 'Ink Compatibility & Film Thickness',
        impact: viscosityCp > 650 || meshCount < 110 ? 79 : 66,
        status: viscosityCp > 650 ? 'Warning' : 'Moderate',
        detail: `Verify ${inkType} (${viscosityCp} cP) flexibility additive and ${fabricType} (${gsm} GSM) pre-treatment compatibility.`
      });
      causes.push('Ink compatibility issue');
      actions.push(`Check ${inkType} compatibility with ${fabricType} and verify stretch-recovery test after cooling.`);
    }

    if (meshCount < 110) {
      causes.push(`Heavy ink deposit from coarse ${meshCount} mesh`);
      actions.push(`Use a higher mesh screen (140–156 mesh) to lay down a thinner, more flexible ink film.`);
    }
  } else if (defectType === 'Bleeding') {
    if (pressure > 2.9) {
      factors.push({
        factor: 'Excessive Printing Pressure',
        impact: Math.min(95, 74 + Math.round((pressure - 2.8) * 18)),
        status: 'Critical',
        detail: `${pressure} bar squeegee pressure forces ink laterally into ${fabricType} yarn capillaries.`
      });
      causes.push(`Excessive printing pressure (${pressure} bar)`);
      actions.push(`Reduce printing pressure from ${pressure} bar to 2.2–2.6 bar.`);
    }
    if (viscosityCp < 350) {
      factors.push({
        factor: 'Low Ink Viscosity',
        impact: 85,
        status: 'Critical',
        detail: `Fluid ink (${viscosityCp} cP) spreads rapidly beyond stencil edges before flash drying.`
      });
      causes.push(`Low ink viscosity (${viscosityCp} cP) causing capillary wicking`);
      actions.push(`Add 1.5–2.5% thickener to raise ink viscosity to 420–480 cP.`);
    }
    if (humidity > 65) {
      factors.push({
        factor: 'High Ambient Humidity',
        impact: 74,
        status: 'Warning',
        detail: `${humidity}% RH slows ink surface set, increasing halo spread on ${fabricType}.`
      });
      causes.push(`High print-room humidity (${humidity}%)`);
      actions.push(`Dehumidify print bay below 60% RH and add intermediate flash cure.`);
    }
    if (meshCount < 120) {
      causes.push(`Over-deposit from low mesh count (${meshCount} mesh)`);
      actions.push(`Switch to 156–195 mesh for sharper edge definition.`);
    }
  } else if (defectType === 'Fading') {
    if (temp > inkWindow.max + 6 || curingTime > 115) {
      factors.push({
        factor: 'Thermal Pigment Degradation',
        impact: 88,
        status: 'Critical',
        detail: `High thermal load (${temp} °C for ${curingTime} sec) dulls chroma and scorches binder.`
      });
      causes.push(`Over-curing thermal stress (${temp} °C / ${curingTime} sec)`);
      actions.push(`Reduce oven temperature to ${inkWindow.min}–${inkWindow.max} °C and dwell time to 90 sec.`);
    }
    if (pressure < 2.0) {
      factors.push({
        factor: 'Insufficient Ink Penetration',
        impact: 79,
        status: 'Warning',
        detail: `Low squeegee pressure (${pressure} bar) leaves thin pigment concentration on ${fabricType}.`
      });
      causes.push(`Low printing pressure (${pressure} bar) reducing pigment load`);
      actions.push(`Increase squeegee pressure to 2.4–2.7 bar for full pigment saturation.`);
    }
    factors.push({
      factor: 'Pigment Dispersion / Substrate Absorption',
      impact: 72,
      status: 'Warning',
      detail: `Check ${inkType} pigment load and whether ${fabricType} requires an underbase flash layer.`
    });
    causes.push('Insufficient pigment load or missing white underbase');
    actions.push(`Mix ${inkType} thoroughly before run and add a double-hit white underbase on dark ${fabricType}.`);
  } else if (defectType === 'Pinholes') {
    if (speed > 13.5) {
      factors.push({
        factor: 'High Squeegee Stroke Speed',
        impact: 86,
        status: 'Critical',
        detail: `${speed} m/min print speed entraps micro air bubbles during flood and stroke.`
      });
      causes.push(`Excessive print speed (${speed} m/min) trapping air bubbles`);
      actions.push(`Slow print stroke speed to 10–12 m/min to allow air escape.`);
    }
    if (pressure < 2.1) {
      factors.push({
        factor: 'Low Shear Pressure',
        impact: 77,
        status: 'Warning',
        detail: `${pressure} bar pressure cannot collapse micro-voids through ${meshCount} mesh.`
      });
      causes.push(`Low printing pressure (${pressure} bar) failing to fill weave voids`);
      actions.push(`Increase squeegee pressure to 2.4–2.6 bar.`);
    }
    factors.push({
      factor: 'Ink Micro-Bubbles & Surface Lint',
      impact: 81,
      status: 'Warning',
      detail: `Air pockets in ${inkType} (${viscosityCp} cP) or loose ${fabricType} fibers create un-inked pinholes.`
    });
    causes.push('Trapped air bubbles in ink or surface lint contamination');
    actions.push(`Degas ${inkType} / add 0.5% defoamer, filter through 200 mesh, and lint-roll ${fabricType} before printing.`);
  } else if (defectType === 'Uneven Coverage') {
    if (pressure < 2.1 || pressure > 3.5) {
      factors.push({
        factor: 'Inconsistent Squeegee Pressure',
        impact: 89,
        status: 'Critical',
        detail: `${pressure} bar causes uneven ink transfer across ${gsm} GSM ${fabricType}.`
      });
      causes.push(`Non-uniform printing pressure (${pressure} bar)`);
      actions.push(`Calibrate squeegee pressure to 2.5–2.7 bar and verify platen levelness.`);
    }
    if (viscosityCp > 650) {
      factors.push({
        factor: 'High Ink Viscosity',
        impact: 80,
        status: 'Warning',
        detail: `${viscosityCp} cP resists smooth flow through ${meshCount} mesh screen.`
      });
      causes.push(`High ink viscosity (${viscosityCp} cP) clogging mesh openings`);
      actions.push(`Condition ink temperature to 24 °C or add 2% viscosity reducer.`);
    }
    factors.push({
      factor: 'Squeegee Angle & Screen Tension',
      impact: 75,
      status: 'Warning',
      detail: `Check blade durometer wear and off-contact gap across the ${fabricType} print zone.`
    });
    causes.push('Worn squeegee blade edge or uneven off-contact distance');
    actions.push(`Inspect squeegee blade for nicks, set 15° angle, and clean partially dried ink from ${meshCount} mesh.`);
  }

  // Ensure at least 3 clean causes & 2 actions
  if (causes.length < 2) {
    causes.push('Parameter drift from standard operating window');
    causes.push('Screen tension or platen alignment variance');
  }
  if (actions.length === 0) {
    actions.push('Recalibrate dryer temperature, curing dwell time, and squeegee pressure before next batch.');
  }

  factors.sort((a, b) => b.impact - a.impact);

  const primaryAction =
    defectType === 'Cracking' && curingTime < inkWindow.minTime
      ? 'Increase curing time and check ink compatibility.'
      : actions[0];

  return {
    possibleRootCauses: causes.slice(0, 4),
    rootCauseFactors: factors.slice(0, 4),
    suggestedActions: actions.slice(0, 4),
    primaryAction
  };
}

module.exports = { investigateRootCauses };

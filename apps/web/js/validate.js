// Client-side input checks, mirroring the server bounds (the server re-checks).
export const WEIGHT_KEYS = ["setup", "late", "early", "energy"];
export const MAX_WEIGHT = 1000000;
export const BOUNDS = { days: [1, 31], cap_min: [1, 1440], limit_s: [1, 300], chg: [0, 0.9] };

function num(raw) {
  if (raw === "" || raw === null || raw === undefined) return NaN;
  return typeof raw === "number" ? raw : Number(String(raw).trim());
}
function check(errors, key, raw, lo, hi, { integer = false, required = true } = {}) {
  if (raw === "" || raw === null || raw === undefined) {
    if (required) errors[key] = "required";
    return undefined;
  }
  const v = num(raw);
  if (!Number.isFinite(v)) { errors[key] = "must be a number"; return undefined; }
  if (integer && !Number.isInteger(v)) { errors[key] = "must be a whole number"; return undefined; }
  if (v < lo || v > hi) { errors[key] = `must be between ${lo} and ${hi}`; return undefined; }
  return v;
}

export function validatePlanForm(f) {
  const errors = {};
  const out = {
    days: check(errors, "days", f.days, ...BOUNDS.days, { integer: true }),
    cap_min: check(errors, "cap_min", f.cap_min, ...BOUNDS.cap_min),
    bucket_time_s: check(errors, "bucket_time_s", f.bucket_time_s, ...BOUNDS.limit_s, { required: false }),
    seq_time_s: check(errors, "seq_time_s", f.seq_time_s, ...BOUNDS.limit_s, { required: false }),
    chg_allowance: check(errors, "chg_allowance", f.chg_allowance, ...BOUNDS.chg, { required: false }),
  };
  if (f.horizon_start) {
    if (Number.isNaN(Date.parse(f.horizon_start))) errors.horizon_start = "not a date (YYYY-MM-DD)";
    else out.horizon_start = f.horizon_start;
  }
  // optional weights: only the fields the user filled are sent; none = engine defaults
  const w = {};
  for (const k of WEIGHT_KEYS) {
    const raw = f[`w_${k}`];
    if (raw === "" || raw === null || raw === undefined) continue;
    const v = check(errors, `w_${k}`, raw, 0, MAX_WEIGHT, { required: false });
    if (v !== undefined) w[k] = v;
  }
  if (Object.keys(w).length) out.weights = w;
  for (const k of Object.keys(out)) if (out[k] === undefined) delete out[k];
  return { ok: Object.keys(errors).length === 0, errors, value: out };
}

// "sku,day,qty" lines (optional header). Returns rows or errors with line numbers.
export function parseActuals(text, asOfDay) {
  const errors = []; const rows = [];
  const lines = String(text || "").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  lines.forEach((line, i) => {
    const parts = line.split(",").map((s) => s.trim());
    if (i === 0 && parts[0].toLowerCase() === "sku") return;
    if (parts.length !== 3) { errors.push(`line ${i + 1}: expected sku,day,qty`); return; }
    const day = Number(parts[1]); const qty = Number(parts[2]);
    if (!parts[0]) errors.push(`line ${i + 1}: empty sku`);
    else if (!Number.isInteger(day) || day < 0) errors.push(`line ${i + 1}: day must be a whole number >= 0`);
    else if (asOfDay !== undefined && day >= asOfDay) errors.push(`line ${i + 1}: day ${day} is not before as_of_day ${asOfDay}`);
    else if (!Number.isFinite(qty) || qty < 0 || parts[2] === "") errors.push(`line ${i + 1}: qty must be a number >= 0`);
    else rows.push({ sku: parts[0], day, qty });
  });
  return { ok: errors.length === 0, errors, rows };
}

export function validateReplanForm(f, horizonDays) {
  const errors = {};
  const as_of_day = check(errors, "as_of_day", f.as_of_day, 1, 31, { integer: true });
  const window_days = check(errors, "window_days", f.window_days, 1, 31, { integer: true });
  const cap_min = check(errors, "cap_min", f.cap_min, ...BOUNDS.cap_min);
  const bucket_time_s = check(errors, "bucket_time_s", f.bucket_time_s, ...BOUNDS.limit_s, { required: false });
  const seq_time_s = check(errors, "seq_time_s", f.seq_time_s, ...BOUNDS.limit_s, { required: false });
  if (as_of_day !== undefined && window_days !== undefined && horizonDays !== undefined
      && as_of_day + window_days > horizonDays) {
    errors.window_days = `as_of_day + window_days must not exceed the planned horizon (${horizonDays} days)`;
  }
  const act = parseActuals(f.actuals, as_of_day);
  if (!act.ok) errors.actuals = act.errors.slice(0, 5).join("; ");
  const value = { as_of_day, window_days, cap_min, bucket_time_s, seq_time_s, actuals: act.rows };
  for (const k of Object.keys(value)) if (value[k] === undefined) delete value[k];
  return { ok: Object.keys(errors).length === 0, errors, value };
}

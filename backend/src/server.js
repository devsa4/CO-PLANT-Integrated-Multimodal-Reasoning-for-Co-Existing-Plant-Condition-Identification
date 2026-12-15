import 'node:process'
import crypto from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import express from 'express'
import cookieParser from 'cookie-parser'
import helmet from 'helmet'
import bcrypt from 'bcryptjs'
import jwt from 'jsonwebtoken'
import rateLimit from 'express-rate-limit'
import { pool } from './db.js'
import { closeOptionalServices, connectOptionalServices, serviceStatus } from './services.js'
import { sendOtpEmail } from './email.js'
import { hashToken, signAccess, signChallenge, verifyChallenge } from './security.js'

const required = ['JWT_ACCESS_SECRET', 'JWT_CHALLENGE_SECRET']
for (const name of required) if (!process.env[name]) throw new Error(`${name} is required`)

const app = express()
const appRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const production = process.env.NODE_ENV === 'production'
const cookieName = 'cplant_refresh'
const refreshDays = Number(process.env.REFRESH_TOKEN_DAYS || 14)
app.disable('x-powered-by')
app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      scriptSrc: ["'self'", 'https://unpkg.com'],
      styleSrc: ["'self'", "'unsafe-inline'", 'https://unpkg.com'],
      imgSrc: ["'self'", 'data:', 'blob:', 'https://tile.openstreetmap.org'],
      connectSrc: ["'self'", 'https://api.mymemory.translated.net', 'https://api.open-meteo.com', 'https://geocoding-api.open-meteo.com'],
      fontSrc: ["'self'", 'https://fonts.gstatic.com', 'data:'],
    },
  },
}))
app.use(express.json({ limit: '32kb' }))
app.use(cookieParser())
app.use((req, res, next) => {
  res.setHeader('Cache-Control', 'no-store')
  next()
})

const authLimiter = rateLimit({ windowMs: 15 * 60 * 1000, limit: 10, standardHeaders: 'draft-7', legacyHeaders: false, message: { error: 'Too many attempts. Try again in a few minutes.' } })
const healthcardLimit = Number(process.env.HEALTHCARD_RATE_LIMIT) || (production ? 12 : 30)
const healthcardLimiter = rateLimit({ windowMs: 15 * 60 * 1000, limit: healthcardLimit, standardHeaders: 'draft-7', legacyHeaders: false, message: { error: 'Too many healthcard requests. Try again in a few minutes.' } })
const soilLimiter = rateLimit({ windowMs: 15 * 60 * 1000, limit: 30, standardHeaders: 'draft-7', legacyHeaders: false, message: { error: 'Too many soil analysis requests. Try again in a few minutes.' } })
const refreshCookieOptions = { httpOnly: true, secure: production || process.env.COOKIE_SECURE === 'true', sameSite: 'strict', path: '/api/auth', maxAge: refreshDays * 24 * 60 * 60 * 1000 }
const normalizedEmail = value => String(value || '').trim().toLowerCase()
const isValidEmail = value => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)

function authenticatedUser(req, res, next) {
  const header = req.headers.authorization || ''
  const token = header.startsWith('Bearer ') ? header.slice(7) : ''
  try {
    const decoded = jwt.verify(token, process.env.JWT_ACCESS_SECRET, { issuer: 'c-plant-api', audience: 'c-plant' })
    if (decoded.type !== 'access') throw new Error('Wrong token type')
    req.authUserId = decoded.sub
    next()
  } catch {
    res.status(401).json({ error: 'Sign in to share a field report.' })
  }
}

async function sendLoginOtp(userId, email) {
  const code = String(crypto.randomInt(0, 1_000_000)).padStart(6, '0')
  const expiresAt = new Date(Date.now() + 5 * 60 * 1000)
  await pool.query(
    `INSERT INTO email_otp_challenges (user_id, code_hash, expires_at, attempts)
     VALUES ($1, $2, $3, 0)
     ON CONFLICT (user_id) DO UPDATE SET code_hash = EXCLUDED.code_hash,
       expires_at = EXCLUDED.expires_at, attempts = 0, created_at = NOW()`,
    [userId, hashToken(code), expiresAt],
  )
  try {
    await sendOtpEmail(email, code)
  } catch (error) {
    await pool.query('DELETE FROM email_otp_challenges WHERE user_id = $1', [userId])
    throw error
  }
}

async function verifyEmailOtp(userId, code) {
  if (!/^\d{6}$/.test(code)) return false
  const client = await pool.connect()
  try {
    await client.query('BEGIN')
    const { rows } = await client.query('SELECT code_hash, expires_at, attempts FROM email_otp_challenges WHERE user_id = $1 FOR UPDATE', [userId])
    const challenge = rows[0]
    if (!challenge || new Date(challenge.expires_at).getTime() < Date.now() || challenge.attempts >= 5) {
      await client.query('DELETE FROM email_otp_challenges WHERE user_id = $1', [userId])
      await client.query('COMMIT')
      return false
    }
    const expected = Buffer.from(challenge.code_hash, 'hex')
    const actual = Buffer.from(hashToken(code), 'hex')
    const valid = expected.length === actual.length && crypto.timingSafeEqual(expected, actual)
    if (!valid) {
      await client.query('UPDATE email_otp_challenges SET attempts = attempts + 1 WHERE user_id = $1', [userId])
      await client.query('COMMIT')
      return false
    }
    await client.query('DELETE FROM email_otp_challenges WHERE user_id = $1', [userId])
    await client.query('COMMIT')
    return true
  } catch (error) {
    await client.query('ROLLBACK')
    throw error
  } finally {
    client.release()
  }
}

function issueRefresh(user, res) {
  const raw = crypto.randomBytes(48).toString('base64url')
  const expires = new Date(Date.now() + refreshDays * 86400000)
  return pool.query('INSERT INTO refresh_sessions (user_id, token_hash, expires_at) VALUES ($1, $2, $3)', [user.id, hashToken(raw), expires])
    .then(() => { res.cookie(cookieName, raw, refreshCookieOptions); return signAccess(user) })
}

app.get('/api/health', async (_req, res) => {
  const optionalServices = await serviceStatus()
  const services = { postgres: 'unavailable', ...optionalServices }
  try { await pool.query('SELECT 1'); services.postgres = 'connected' } catch {}
  res.status(services.postgres === 'connected' ? 200 : 503).json({ status: services.postgres === 'connected' ? 'ok' : 'degraded', services })
})

// Stream leaf photos to the separately hosted Python inference service. Images
// are not persisted by this API; the model returns only a label and score.
// CNN predictions stay available independently of healthcard/LLM rate limits.
// Upload size and upstream timeouts still bound each individual request.
app.post('/api/scan', async (req, res) => {
  const modelServiceUrl = process.env.MODEL_SERVICE_URL
  if (!modelServiceUrl) return res.status(503).json({ error: 'The leaf analysis service is not configured.' })
  const contentType = req.headers['content-type'] || ''
  if (!contentType.toLowerCase().startsWith('multipart/form-data;')) {
    return res.status(415).json({ error: 'Upload a leaf photo using the file form.' })
  }
  const contentLength = Number(req.headers['content-length'])
  if (Number.isFinite(contentLength) && contentLength > 10 * 1024 * 1024 + 64 * 1024) {
    return res.status(413).json({ error: 'Choose an image smaller than 10 MB.' })
  }
  try {
    const upstream = await fetch(`${modelServiceUrl.replace(/\/$/, '')}/predict`, {
      method: 'POST',
      headers: { 'content-type': contentType },
      body: req,
      duplex: 'half',
      signal: AbortSignal.timeout(120000),
    })
    const responseBody = Buffer.from(await upstream.arrayBuffer())
    res.status(upstream.status)
      .type(upstream.headers.get('content-type') || 'application/json')
      .send(responseBody)
  } catch (error) {
    console.error('Leaf model request failed:', error.message)
    res.status(error.name === 'TimeoutError' ? 504 : 503).json({
      error: error.name === 'TimeoutError' ? 'Leaf analysis took too long. Try a smaller photo.' : 'Could not reach the leaf analysis service. Make sure its Python server is running.',
    })
  }
})

// Keep soil inference behind the same-origin API so browsers and phones do not
// need direct access to the Python model service.
app.post('/api/soil-predict', soilLimiter, async (req, res) => {
  const modelServiceUrl = process.env.MODEL_SERVICE_URL
  if (!modelServiceUrl) return res.status(503).json({ error: 'The soil analysis service is not configured.' })
  try {
    const upstream = await fetch(`${modelServiceUrl.replace(/\/$/, '')}/soil/predict`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(req.body),
      signal: AbortSignal.timeout(30000),
    })
    const responseBody = Buffer.from(await upstream.arrayBuffer())
    res.status(upstream.status)
      .type(upstream.headers.get('content-type') || 'application/json')
      .send(responseBody)
  } catch (error) {
    console.error('Soil model request failed:', error.message)
    res.status(error.name === 'TimeoutError' ? 504 : 503).json({
      error: error.name === 'TimeoutError' ? 'Soil analysis took too long. Please try again.' : 'Could not reach the soil analysis service. Make sure its Python server is running.',
    })
  }
})

// Run the soil model when a complete lab profile accompanies a leaf prediction,
// pass both model outputs to the private RAG healthcard service, then persist the
// card and exact model outputs under the signed-in user's account.
app.post('/api/healthcards', healthcardLimiter, authenticatedUser, async (req, res, next) => {
  const modelServiceUrl = process.env.MODEL_SERVICE_URL
  const ragServiceUrl = process.env.RAG_SERVICE_URL
  const ragToken = process.env.CPLANT_RAG_TOKEN
  const crop = String(req.body.crop || '').trim().slice(0, 60)
  const disease = String(req.body.diagnosis || '').trim().slice(0, 160)
  const confidencePercent = Number(req.body.confidence)
  if (!crop || !disease || !Number.isFinite(confidencePercent) || confidencePercent < 0 || confidencePercent > 100) {
    return res.status(400).json({ error: 'Provide a crop, model diagnosis, and confidence from 0 to 100.' })
  }
  if (!ragServiceUrl || !ragToken) return res.status(503).json({ error: 'The private healthcard service is not configured.' })

  try {
    const reportId = crypto.randomUUID()
    let soilPrediction = null
    let soil = null
    const profile = req.body.soilProfile
    if (profile != null) {
      const soilKeys = ['N', 'P', 'K', 'pH', 'EC', 'OC', 'S', 'Zn', 'Fe', 'Cu', 'Mn', 'B']
      if (!profile || typeof profile !== 'object' || Array.isArray(profile) || soilKeys.some(key => !Number.isFinite(profile[key]) || profile[key] < 0) || profile.pH > 14) {
        return res.status(400).json({ error: 'Soil analysis needs all 12 non-negative measurements from the soil test and pH from 0 to 14.' })
      }
      if (!modelServiceUrl) return res.status(503).json({ error: 'The soil model service is not configured.' })
      const soilResponse = await fetch(`${modelServiceUrl.replace(/\/$/, '')}/soil/predict?include_shap=false`, {
        method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(profile),
        signal: AbortSignal.timeout(30000),
      })
      soilPrediction = await soilResponse.json().catch(() => ({}))
      if (!soilResponse.ok) return res.status(soilResponse.status).json({ error: soilPrediction.detail || soilPrediction.error || 'The soil model could not analyze this profile.' })
      const units = { N: 'kg/ha', P: 'kg/ha', K: 'kg/ha', pH: '', EC: 'dS/m', OC: '%', S: 'mg/kg', Zn: 'mg/kg', Fe: 'mg/kg', Cu: 'mg/kg', Mn: 'mg/kg', B: 'mg/kg' }
      const names = { N: 'nitrogen', P: 'phosphorus', K: 'potassium', pH: 'pH', EC: 'electrical conductivity', OC: 'organic carbon', S: 'sulphur', Zn: 'zinc', Fe: 'iron', Cu: 'copper', Mn: 'manganese', B: 'boron' }
      soil = {
        fertility_class: String(soilPrediction.fertility || '').toLowerCase(),
        parameters: soilKeys.map(key => ({
          name: names[key],
          value: key in (soilPrediction.nutrients || {}) ? Number(soilPrediction.nutrients[key].value) : profile[key],
          unit: units[key],
          status: String(soilPrediction.nutrients?.[key]?.status || 'unassessed').toLowerCase(),
        })),
      }
    }

    const modelReport = {
      report_id: reportId,
      crop,
      visual: { predictions: [{ disease, confidence: confidencePercent / 100 }] },
      ...(soil ? { soil } : {}),
    }
    // Keep a human-readable input artifact for every combined model report.
    // In Docker this directory is bind-mounted to ./data/rag-inputs on the host.
    const reportDirectory = process.env.RAG_REPORTS_DIR || path.join(appRoot, 'data', 'rag-inputs')
    await mkdir(reportDirectory, { recursive: true })
    const reportFileName = `${reportId}.json`
    const reportFilePath = path.join(reportDirectory, reportFileName)
    await writeFile(reportFilePath, `${JSON.stringify(modelReport, null, 2)}\n`, { encoding: 'utf8', flag: 'wx' })
    const ragRequestJson = await readFile(reportFilePath, 'utf8')
    const ragResponse = await fetch(`${ragServiceUrl.replace(/\/$/, '')}/report`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'X-CPLANT-RAG-Token': ragToken },
      body: ragRequestJson,
      signal: AbortSignal.timeout(600000),
    })
    const healthcard = await ragResponse.json().catch(() => ({}))
    if (!ragResponse.ok) {
      console.error('Healthcard service returned', ragResponse.status, healthcard.error || healthcard.message || '')
      return res.status(ragResponse.status >= 500 ? 503 : ragResponse.status).json({ error: healthcard.error || 'Could not generate a healthcard. Please try again.' })
    }
    const modelOutputs = { visual: modelReport.visual, soil: soilPrediction }
    await pool.query(
      'INSERT INTO healthcards (report_id, user_id, crop, model_outputs, healthcard) VALUES ($1, $2, $3, $4::jsonb, $5::jsonb)',
      [reportId, req.authUserId, crop, JSON.stringify(modelOutputs), JSON.stringify(healthcard)],
    )
    res.status(201).json({ healthcard, soilPrediction, reportFile: `data/rag-inputs/${reportFileName}` })
  } catch (error) {
    if (error.name === 'TimeoutError') return res.status(504).json({ error: 'Healthcard generation took too long. Please try again.' })
    console.error('Healthcard integration failed:', error.message)
    next(error)
  }
})

app.get('/api/healthcards/latest', authLimiter, authenticatedUser, async (req, res, next) => {
  try {
    const { rows } = await pool.query(
      'SELECT report_id, crop, healthcard, created_at FROM healthcards WHERE user_id = $1 ORDER BY created_at DESC LIMIT 1',
      [req.authUserId],
    )
    if (!rows[0]) return res.status(404).json({ error: 'No healthcard saved yet.' })
    res.json(rows[0])
  } catch (error) { next(error) }
})

app.get('/api/healthcards/:reportId', authLimiter, authenticatedUser, async (req, res, next) => {
  try {
    const { rows } = await pool.query(
      'SELECT report_id, crop, healthcard, created_at FROM healthcards WHERE report_id = $1 AND user_id = $2',
      [req.params.reportId, req.authUserId],
    )
    if (!rows[0]) return res.status(404).json({ error: 'Healthcard not found.' })
    res.json(rows[0])
  } catch (error) { next(error) }
})

// Only opted-in, coarse-location farmer reports are public. These are observations,
// not verified disease diagnoses or official surveillance records.
app.get('/api/community/reports', async (req, res, next) => {
  try {
    const days = Math.max(1, Math.min(90, Number(req.query.days) || 30))
    const crop = String(req.query.crop || 'all').slice(0, 40)
    const area = String(req.query.area || 'all').trim().slice(0, 100)
    const { rows } = await pool.query(
      `SELECT r.id, r.crop, r.issue, r.field_status, r.details, r.area_name,
         CASE WHEN r.show_name THEN u.name ELSE 'Community grower' END AS grower,
         round(ST_Y(r.location::geometry)::numeric, 2)::float8 AS latitude,
         round(ST_X(r.location::geometry)::numeric, 2)::float8 AS longitude,
         r.created_at
       FROM community_reports r JOIN users u ON u.id = r.user_id
       WHERE r.created_at >= NOW() - ($1::int * INTERVAL '1 day')
         AND ($2 = 'all' OR r.crop = $2)
         AND ($3 = 'all' OR lower(r.area_name) = lower($3))
       ORDER BY r.created_at DESC LIMIT 500`,
      [days, crop, area],
    )
    const summary = await pool.query(
      `SELECT COUNT(*)::int AS report_count,
         COUNT(DISTINCT lower(area_name))::int AS area_count,
         COUNT(DISTINCT crop)::int AS crop_count,
         COALESCE((SELECT issue FROM community_reports WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day')
           AND ($2 = 'all' OR crop = $2) AND ($3 = 'all' OR lower(area_name) = lower($3))
           GROUP BY issue ORDER BY COUNT(*) DESC, issue LIMIT 1), '') AS common_issue,
         (SELECT crop FROM community_reports WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day')
           AND ($2 = 'all' OR crop = $2) AND ($3 = 'all' OR lower(area_name) = lower($3))
           GROUP BY crop ORDER BY COUNT(*) DESC, crop LIMIT 1) AS common_crop
       FROM community_reports WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day')
         AND ($2 = 'all' OR crop = $2) AND ($3 = 'all' OR lower(area_name) = lower($3))`,
      [days, crop, area],
    )
    const areas = await pool.query(
      `SELECT DISTINCT area_name FROM community_reports WHERE created_at >= NOW() - ($1::int * INTERVAL '1 day') ORDER BY area_name LIMIT 100`,
      [days],
    )
    res.json({ reports: rows, summary: summary.rows[0], areas: areas.rows.map(row => row.area_name), refreshedAt: new Date().toISOString(), windowDays: days })
  } catch (error) { next(error) }
})

app.post('/api/community/reports', authLimiter, authenticatedUser, async (req, res, next) => {
  try {
    const crop = String(req.body.crop || '').trim()
    const issue = String(req.body.issue || '').trim()
    const status = String(req.body.fieldStatus || 'needs_attention')
    const details = String(req.body.details || '').trim()
    const area = String(req.body.area || '').trim()
    const latitude = Number(req.body.latitude)
    const longitude = Number(req.body.longitude)
    if (!['Tomato', 'Maize', 'Rice', 'Other crop'].includes(crop)) return res.status(400).json({ error: 'Choose a crop.' })
    if (!issue || issue.length > 120) return res.status(400).json({ error: 'Describe the issue in 120 characters or fewer.' })
    if (!['needs_attention', 'monitoring', 'recovering'].includes(status)) return res.status(400).json({ error: 'Choose a valid field status.' })
    if (details.length < 5 || details.length > 600) return res.status(400).json({ error: 'Add 5–600 characters of field detail.' })
    if (area.length < 2 || area.length > 100) return res.status(400).json({ error: 'Enter your district or area.' })
    if (!req.body.shareLocation || !Number.isFinite(latitude) || !Number.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return res.status(400).json({ error: 'Choose to share an approximate location and use the location button.' })
    // Round before storing: a public pin never reveals a precise field location.
    const coarseLat = Math.round(latitude * 100) / 100
    const coarseLon = Math.round(longitude * 100) / 100
    const { rows } = await pool.query(
      `INSERT INTO community_reports (user_id, crop, issue, field_status, details, area_name, location, show_name)
       VALUES ($1,$2,$3,$4,$5,$6,ST_SetSRID(ST_MakePoint($7,$8),4326)::geography,$9)
       RETURNING id, created_at`,
      [req.authUserId, crop, issue, status, details, area, coarseLon, coarseLat, Boolean(req.body.showName)],
    )
    res.status(201).json({ report: rows[0] })
  } catch (error) { next(error) }
})

app.post('/api/auth/register', authLimiter, async (req, res, next) => {
  try {
    const name = String(req.body.name || '').trim()
    const email = normalizedEmail(req.body.email)
    const password = String(req.body.password || '')
    if (name.length < 2 || name.length > 80) return res.status(400).json({ error: 'Enter a name between 2 and 80 characters.' })
    if (!isValidEmail(email) || email.length > 254) return res.status(400).json({ error: 'Enter a valid email address.' })
    if (password.length < 12 || password.length > 128) return res.status(400).json({ error: 'Password must be between 12 and 128 characters.' })
    const passwordHash = await bcrypt.hash(password, 12)
    const { rows } = await pool.query('INSERT INTO users (name, email, password_hash) VALUES ($1, $2, $3) RETURNING id, email', [name, email, passwordHash])
    try {
      await sendLoginOtp(rows[0].id, rows[0].email)
    } catch (error) {
      await pool.query('DELETE FROM users WHERE id = $1', [rows[0].id])
      throw error
    }
    res.status(201).json({ challengeToken: signChallenge(rows[0]) })
  } catch (error) {
    if (error.code === '23505') return res.status(409).json({ error: 'An account with that email already exists.' })
    next(error)
  }
})

app.post('/api/auth/login', authLimiter, async (req, res, next) => {
  try {
    const email = normalizedEmail(req.body.email)
    const { rows } = await pool.query('SELECT id, email, password_hash, two_factor_enabled FROM users WHERE email = $1', [email])
    const user = rows[0]
    if (!user || !(await bcrypt.compare(String(req.body.password || ''), user.password_hash))) return res.status(401).json({ error: 'Email or password is incorrect.' })
    await sendLoginOtp(user.id, user.email)
    res.json({ challengeToken: signChallenge(user) })
  } catch (error) { next(error) }
})

app.post('/api/auth/verify-otp', authLimiter, async (req, res, next) => {
  try {
    let challenge
    try { challenge = verifyChallenge(String(req.body.challengeToken || '')) } catch { return res.status(401).json({ error: 'Your verification session expired. Please sign in again.' }) }
    const { rows } = await pool.query('SELECT id, name, email FROM users WHERE id = $1', [challenge.sub])
    const user = rows[0]
    if (!user) return res.status(401).json({ error: 'Account not found.' })
    const code = String(req.body.code || '')
    if (!(await verifyEmailOtp(user.id, code))) return res.status(401).json({ error: 'That email code is incorrect or expired. Request a new code and try again.' })
    const accessToken = await issueRefresh(user, res)
    res.json({ accessToken, user: { id: user.id, name: user.name, email: user.email }, tokenType: 'Bearer', expiresIn: process.env.ACCESS_TOKEN_TTL || '15m' })
  } catch (error) { next(error) }
})

app.post('/api/auth/resend-otp', authLimiter, async (req, res, next) => {
  try {
    let challenge
    try { challenge = verifyChallenge(String(req.body.challengeToken || '')) } catch { return res.status(401).json({ error: 'Your verification session expired. Please sign in again.' }) }
    const { rows } = await pool.query('SELECT id, email FROM users WHERE id = $1', [challenge.sub])
    const user = rows[0]
    if (!user) return res.status(401).json({ error: 'Account not found.' })
    await sendLoginOtp(user.id, user.email)
    res.json({ message: 'A new code was sent.' })
  } catch (error) { next(error) }
})

app.post('/api/auth/refresh', async (req, res, next) => {
  try {
    const raw = req.cookies[cookieName]
    if (!raw) return res.status(401).json({ error: 'Sign in required.' })
    const client = await pool.connect()
    try {
      await client.query('BEGIN')
      const { rows } = await client.query('SELECT s.id AS session_id, u.id, u.name, u.email FROM refresh_sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = $1 AND s.expires_at > NOW() AND s.revoked_at IS NULL FOR UPDATE OF s', [hashToken(raw)])
      const user = rows[0]
      if (!user) { await client.query('ROLLBACK'); res.clearCookie(cookieName, refreshCookieOptions); return res.status(401).json({ error: 'Session expired. Please sign in again.' }) }
      await client.query('UPDATE refresh_sessions SET revoked_at = NOW() WHERE id = $1', [user.session_id])
      const rotated = crypto.randomBytes(48).toString('base64url')
      await client.query('INSERT INTO refresh_sessions (user_id, token_hash, expires_at) VALUES ($1, $2, $3)', [user.id, hashToken(rotated), new Date(Date.now() + refreshDays * 86400000)])
      await client.query('COMMIT')
      res.cookie(cookieName, rotated, refreshCookieOptions)
      res.json({ accessToken: signAccess(user), user: { id: user.id, name: user.name, email: user.email }, tokenType: 'Bearer', expiresIn: process.env.ACCESS_TOKEN_TTL || '15m' })
    } catch (error) { await client.query('ROLLBACK'); throw error } finally { client.release() }
  } catch (error) { next(error) }
})

app.post('/api/auth/logout', async (req, res, next) => {
  try {
    const raw = req.cookies[cookieName]
    if (raw) await pool.query('UPDATE refresh_sessions SET revoked_at = NOW() WHERE token_hash = $1 AND revoked_at IS NULL', [hashToken(raw)])
    res.clearCookie(cookieName, refreshCookieOptions)
    res.status(204).end()
  } catch (error) { next(error) }
})

app.get('/api/me', async (req, res, next) => {
  try {
    const header = req.headers.authorization || ''
    const token = header.startsWith('Bearer ') ? header.slice(7) : ''
    let decoded
    try { decoded = jwt.verify(token, process.env.JWT_ACCESS_SECRET, { issuer: 'c-plant-api', audience: 'c-plant' }) } catch { return res.status(401).json({ error: 'Sign in required.' }) }
    if (decoded.type !== 'access') return res.status(401).json({ error: 'Sign in required.' })
    const { rows } = await pool.query('SELECT id, name, email, created_at FROM users WHERE id = $1', [decoded.sub])
    if (!rows[0]) return res.status(401).json({ error: 'Account not found.' })
    res.json({ user: rows[0] })
  } catch (error) { next(error) }
})

app.use((error, _req, res, _next) => {
  console.error(error)
  res.status(500).json({ error: production ? 'The server could not complete that request.' : error.message })
})

const server = app.listen(Number(process.env.PORT || 3000), '0.0.0.0', () => console.log(`CO-PLANT API listening on ${process.env.PORT || 3000}`))
connectOptionalServices().catch(error => console.error('Optional services are not ready:', error.message))
async function shutdown() { server.close(); await closeOptionalServices(); await pool.end(); process.exit(0) }
process.on('SIGTERM', shutdown)
process.on('SIGINT', shutdown)

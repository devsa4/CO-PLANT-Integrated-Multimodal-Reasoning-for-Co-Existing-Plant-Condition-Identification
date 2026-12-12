import 'node:process'
import crypto from 'node:crypto'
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
const production = process.env.NODE_ENV === 'production'
const cookieName = 'cplant_refresh'
const refreshDays = Number(process.env.REFRESH_TOKEN_DAYS || 14)
app.disable('x-powered-by')
app.use(helmet())
app.use(express.json({ limit: '32kb' }))
app.use(cookieParser())
app.use((req, res, next) => {
  res.setHeader('Cache-Control', 'no-store')
  next()
})

const authLimiter = rateLimit({ windowMs: 15 * 60 * 1000, limit: 10, standardHeaders: 'draft-7', legacyHeaders: false, message: { error: 'Too many attempts. Try again in a few minutes.' } })
const refreshCookieOptions = { httpOnly: true, secure: production || process.env.COOKIE_SECURE === 'true', sameSite: 'strict', path: '/api/auth', maxAge: refreshDays * 24 * 60 * 60 * 1000 }
const normalizedEmail = value => String(value || '').trim().toLowerCase()
const isValidEmail = value => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)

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

const server = app.listen(Number(process.env.PORT || 3000), '0.0.0.0', () => console.log(`C-PLANT API listening on ${process.env.PORT || 3000}`))
connectOptionalServices().catch(error => console.error('Optional services are not ready:', error.message))
async function shutdown() { server.close(); await closeOptionalServices(); await pool.end(); process.exit(0) }
process.on('SIGTERM', shutdown)
process.on('SIGINT', shutdown)

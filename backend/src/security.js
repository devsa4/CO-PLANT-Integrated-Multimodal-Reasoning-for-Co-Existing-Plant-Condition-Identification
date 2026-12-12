import crypto from 'node:crypto'
import jwt from 'jsonwebtoken'

export function signAccess(user) {
  return jwt.sign({ sub: user.id, email: user.email, type: 'access' }, process.env.JWT_ACCESS_SECRET, { expiresIn: process.env.ACCESS_TOKEN_TTL || '15m', issuer: 'c-plant-api', audience: 'c-plant' })
}

export function signChallenge(user) {
  return jwt.sign({ sub: user.id, type: 'mfa-challenge' }, process.env.JWT_CHALLENGE_SECRET, { expiresIn: '5m', issuer: 'c-plant-api', audience: 'c-plant' })
}

export function verifyChallenge(token) {
  const decoded = jwt.verify(token, process.env.JWT_CHALLENGE_SECRET, { issuer: 'c-plant-api', audience: 'c-plant' })
  if (decoded.type !== 'mfa-challenge') throw new Error('Invalid authentication challenge')
  return decoded
}

export function hashToken(token) {
  return crypto.createHash('sha256').update(token).digest('hex')
}

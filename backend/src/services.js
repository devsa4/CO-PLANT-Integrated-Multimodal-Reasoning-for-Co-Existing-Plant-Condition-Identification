import { S3Client, HeadBucketCommand } from '@aws-sdk/client-s3'
import { createClient } from 'redis'

const redis = process.env.REDIS_URL ? createClient({ url: process.env.REDIS_URL }) : null
if (redis) redis.on('error', error => console.error('Redis connection:', error.message))

const s3 = process.env.S3_ENDPOINT ? new S3Client({
  endpoint: process.env.S3_ENDPOINT,
  region: process.env.S3_REGION || 'us-east-1',
  forcePathStyle: true,
  credentials: { accessKeyId: process.env.S3_ACCESS_KEY || 'cplant', secretAccessKey: process.env.S3_SECRET_KEY || 'cplant-local-only' },
}) : null

export async function connectOptionalServices() {
  if (redis && !redis.isOpen) await redis.connect()
}

export async function serviceStatus() {
  const status = { redis: 'not configured', objectStorage: 'not configured', chroma: 'not configured' }
  if (redis) {
    try { status.redis = (await redis.ping()) === 'PONG' ? 'connected' : 'unavailable' } catch { status.redis = 'unavailable' }
  }
  if (s3 && process.env.S3_BUCKET) {
    try { await s3.send(new HeadBucketCommand({ Bucket: process.env.S3_BUCKET })); status.objectStorage = 'connected' } catch { status.objectStorage = 'unavailable' }
  }
  if (process.env.CHROMA_URL) {
    try {
      const response = await fetch(`${process.env.CHROMA_URL.replace(/\/$/, '')}/api/v2/heartbeat`, { signal: AbortSignal.timeout(1500) })
      status.chroma = response.ok ? 'connected' : 'unavailable'
    } catch { status.chroma = 'unavailable' }
  }
  return status
}

export async function closeOptionalServices() {
  if (redis?.isOpen) await redis.quit()
  s3?.destroy()
}

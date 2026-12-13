import { readFile, readdir } from 'node:fs/promises'
import { pool } from './db.js'

try {
  const directory = new URL('../migrations/', import.meta.url)
  const files = (await readdir(directory)).filter(file => /^\d+_.+\.sql$/.test(file)).sort()
  for (const file of files) {
    await pool.query(await readFile(new URL(file, directory), 'utf8'))
    console.log(`Applied ${file}.`)
  }
} finally {
  await pool.end()
}

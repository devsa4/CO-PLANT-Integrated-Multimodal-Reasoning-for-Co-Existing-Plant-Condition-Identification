import nodemailer from 'nodemailer'

const host = process.env.SMTP_HOST?.trim()
const username = process.env.SMTP_USER?.trim()
const password = process.env.SMTP_PASS
const from = process.env.SMTP_FROM?.trim()
const port = Number(process.env.SMTP_PORT || 587)
const secure = process.env.SMTP_SECURE === 'true' || port === 465

const transporter = host && username && password && from
  ? nodemailer.createTransport({
      host,
      port,
      secure,
      requireTLS: !secure,
      auth: { user: username, pass: password },
      connectionTimeout: 10_000,
      greetingTimeout: 10_000,
      socketTimeout: 15_000,
    })
  : null

export async function sendOtpEmail(to, code) {
  if (!transporter) {
    throw new Error('Email delivery is not configured. Add SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, and SMTP_FROM to .env, then restart CO-PLANT.')
  }

  try {
    await transporter.sendMail({
      from,
      to,
      subject: 'Your CO-PLANT sign-in code',
      text: `Your CO-PLANT one-time code is ${code}. It expires in five minutes. Do not share this code.`,
      html: `<div style="font-family:Arial,sans-serif;color:#25372c;max-width:480px;margin:0 auto;padding:28px"><p style="color:#557753;font-weight:bold;letter-spacing:.08em">CO-PLANT</p><h1 style="font-size:24px">Your sign-in code</h1><p>Enter this code in CO-PLANT to continue:</p><p style="font-size:32px;font-weight:bold;letter-spacing:8px;background:#f4f7ef;padding:18px;border-radius:10px;text-align:center">${code}</p><p>This code expires in five minutes. If you did not request it, you can ignore this email.</p></div>`,
    })
  } catch (error) {
    console.error('CO-PLANT email delivery failed:', error.code || error.name || 'unknown error')
    throw new Error('We could not send your sign-in code. Check the SMTP settings and try again.')
  }
}

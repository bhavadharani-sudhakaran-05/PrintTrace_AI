const nodemailer = require('nodemailer');

function isSmtpConfigured() {
  return Boolean(process.env.SMTP_USER && process.env.SMTP_PASS);
}

function createTransporter() {
  return nodemailer.createTransport({
    host: process.env.SMTP_HOST || 'smtp.gmail.com',
    port: Number(process.env.SMTP_PORT || 587),
    secure: process.env.SMTP_SECURE === 'true',
    auth: {
      user: process.env.SMTP_USER,
      pass: process.env.SMTP_PASS
    }
  });
}

async function sendVerificationEmail(toEmail, fullName, code) {
  const transporter = createTransporter();
  const from = process.env.SMTP_FROM || `"PrintTrace AI" <${process.env.SMTP_USER}>`;

  await transporter.sendMail({
    from,
    to: toEmail,
    subject: 'Verify your PrintTrace AI account',
    html: `
      <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px;">
        <h2 style="color: #19163A; margin: 0 0 8px;">Welcome to <span style="color: #7344EC;">PrintTrace AI</span></h2>
        <p style="color: #475569; font-size: 14px;">Hi ${fullName},</p>
        <p style="color: #475569; font-size: 14px;">Use the 6-digit verification code below to verify your email address:</p>
        <div style="font-size: 28px; font-weight: bold; letter-spacing: 6px; color: #6D3AED; background: #F5F3FF; padding: 14px 20px; border-radius: 10px; text-align: center; margin: 18px 0;">
          ${code}
        </div>
        <p style="color: #64748B; font-size: 12px;">This code expires in 10 minutes. If you did not create an account, you can safely ignore this email.</p>
      </div>
    `
  });
}

async function sendPasswordResetEmail(toEmail, fullName, code) {
  const transporter = createTransporter();
  const from = process.env.SMTP_FROM || `"PrintTrace AI" <${process.env.SMTP_USER}>`;

  await transporter.sendMail({
    from,
    to: toEmail,
    subject: 'PrintTrace AI — Password Reset Code',
    html: `
      <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px;">
        <h2 style="color: #19163A; margin: 0 0 8px;">Password Reset Request</h2>
        <p style="color: #475569; font-size: 14px;">Hi ${fullName},</p>
        <p style="color: #475569; font-size: 14px;">Enter this 6-digit code in PrintTrace AI to reset your password:</p>
        <div style="font-size: 28px; font-weight: bold; letter-spacing: 6px; color: #6D3AED; background: #F5F3FF; padding: 14px 20px; border-radius: 10px; text-align: center; margin: 18px 0;">
          ${code}
        </div>
        <p style="color: #64748B; font-size: 12px;">This code expires in 10 minutes.</p>
      </div>
    `
  });
}

module.exports = { isSmtpConfigured, sendVerificationEmail, sendPasswordResetEmail };

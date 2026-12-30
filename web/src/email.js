// Signup emails: the wording, and the MIME message that carries it with the logo.
import { escapeHtml } from "./layout.js";

function wording(kind, links) {
  if (kind === "already") {
    return {
      subject: "You're already signed up to Freeload",
      heading: "You're already in.",
      lines: ["Someone, probably you, tried to sign this address up again. There's nothing you need to do."],
      button: null,
      note: "Want to stop the alerts instead?",
      noteLink: ["Unsubscribe", links.unsubscribe],
    };
  }
  return {
    subject: "Confirm your Freeload signup",
    heading: "Is this you?",
    lines: ["Someone asked for free game alerts to be sent to this address."],
    button: ["Confirm my email", links.confirm],
    note: "The link works for 7 days. If this wasn't you, ignore this email and you won't hear from us again.",
    noteLink: null,
  };
}

export function renderSignupEmail(kind, origin, token) {
  const copy = wording(kind, {
    confirm: `${origin}/confirm?token=${token}`,
    unsubscribe: `${origin}/unsubscribe?token=${token}`,
  });
  const link = copy.button ?? copy.noteLink;
  const text = [copy.heading, "", ...copy.lines, "", `${link[0]}: ${link[1]}`, "", copy.note].join("\n");

  const paragraph = (value) =>
    `<p style="margin:0 0 14px; font-size:15px; line-height:23px; color:#e8e8ee;">${escapeHtml(value)}</p>`;
  const button = copy.button
    ? `<p style="margin:18px 0;"><a href="${escapeHtml(copy.button[1])}" style="display:inline-block; padding:13px 30px; border-radius:9px; background:#ffd23f; color:#1f2a44; font-weight:700; text-decoration:none;">${escapeHtml(copy.button[0])}</a></p>`
    : "";
  const noteLink = copy.noteLink
    ? ` <a href="${escapeHtml(copy.noteLink[1])}" style="color:#ffd23f;">${escapeHtml(copy.noteLink[0])}</a>`
    : "";
  const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="color-scheme" content="dark"></head>
<body style="margin:0; padding:0; background:#0b0b12;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#0b0b12"><tr><td align="center" style="padding:32px 20px; font-family:'Segoe UI', Helvetica, Arial, sans-serif;">
<div style="max-width:460px;">
<img src="cid:freeload-logo" alt="" width="84" height="84" style="display:block; margin:0 auto 18px;">
<h1 style="margin:0 0 12px; font-size:23px; color:#ffffff;">${escapeHtml(copy.heading)}</h1>
${copy.lines.map(paragraph).join("\n")}
${button}
<p style="margin:0; font-size:13px; line-height:19px; color:#9ca3af;">${escapeHtml(copy.note)}${noteLink}</p>
</div>
</td></tr></table>
</body></html>`;
  return { subject: copy.subject, text, html };
}

function base64(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  // 76 characters a line. Base64 never contains ".", so SMTP needs no escaping.
  return btoa(binary).replace(/.{76}/g, "$&\r\n");
}

export function buildMessage({ from, to, subject, text, html, logo, unsubscribeUrl, date = new Date() }) {
  const id = crypto.randomUUID();
  const alternative = `alt-${id}`;
  const related = `rel-${id}`;
  const encoded = (value) => base64(new TextEncoder().encode(value));
  return [
    `From: Freeload <${from}>`,
    `To: <${to}>`,
    `Subject: ${subject}`,
    `Date: ${date.toUTCString().replace("GMT", "+0000")}`,
    `Message-ID: <${id}@${from.split("@")[1]}>`,
    "MIME-Version: 1.0",
    // The mail app's own unsubscribe button.
    ...(unsubscribeUrl
      ? [`List-Unsubscribe: <${unsubscribeUrl}>`, "List-Unsubscribe-Post: List-Unsubscribe=One-Click"]
      : []),
    `Content-Type: multipart/alternative; boundary="${alternative}"`,
    "",
    `--${alternative}`,
    "Content-Type: text/plain; charset=utf-8",
    "Content-Transfer-Encoding: base64",
    "",
    encoded(text),
    `--${alternative}`,
    `Content-Type: multipart/related; boundary="${related}"`,
    "",
    `--${related}`,
    "Content-Type: text/html; charset=utf-8",
    "Content-Transfer-Encoding: base64",
    "",
    encoded(html),
    `--${related}`,
    "Content-Type: image/png",
    "Content-Transfer-Encoding: base64",
    "Content-ID: <freeload-logo>",
    'Content-Disposition: inline; filename="freeload-logo.png"',
    "",
    base64(logo),
    `--${related}--`,
    "",
    `--${alternative}--`,
  ].join("\r\n");
}

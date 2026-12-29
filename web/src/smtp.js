// The smallest SMTP conversation that sends one prepared message over TLS.
export async function converse(socket, { username, password, to, message }) {
  const reader = socket.readable.getReader();
  const writer = socket.writable.getWriter();
  const decoder = new TextDecoder();
  const encoder = new TextEncoder();
  let buffer = "";

  // A reply ends at a line with a space after its code ("250 OK", not "250-...").
  async function reply(step, expected) {
    let match;
    while (!(match = buffer.match(/^(?:\d{3}-.*\r\n)*(\d{3}) .*\r\n/))) {
      const { value, done } = await reader.read();
      if (done) throw new Error(`${step}: the server closed the connection`);
      buffer += decoder.decode(value, { stream: true });
    }
    buffer = buffer.slice(match[0].length);
    // The code only: the server's words can contain addresses, and errors are logged.
    if (match[1] !== expected) throw new Error(`${step}: SMTP code ${match[1]}`);
  }

  async function command(line, step, expected) {
    await writer.write(encoder.encode(line + "\r\n"));
    await reply(step, expected);
  }

  await reply("Connect", "220");
  await command("EHLO freeload.invalid", "Hello", "250");
  await command("AUTH PLAIN " + btoa(`\0${username}\0${password}`), "Sign in", "235");
  await command(`MAIL FROM:<${username}>`, "Sender", "250");
  await command(`RCPT TO:<${to}>`, "Recipient", "250");
  await command("DATA", "Start message", "354");
  await command(message + "\r\n.", "Send message", "250");
  await writer.write(encoder.encode("QUIT\r\n"));
}

export async function sendOverGmail(connect, details, timeoutMs = 20000) {
  const socket = connect({ hostname: "smtp.gmail.com", port: 465 }, { secureTransport: "on" });
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error("Gmail did not answer in time")), timeoutMs);
  });
  try {
    await Promise.race([converse(socket, details), timeout]);
  } finally {
    clearTimeout(timer);
    await socket.close();
  }
}

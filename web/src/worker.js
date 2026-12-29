import { connect } from "cloudflare:sockets";
import { handle } from "./app.js";
import { sendOverGmail } from "./smtp.js";
import { passedBotCheck } from "./turnstile.js";

export default {
  fetch(request, env) {
    return handle(request, env, {
      now: () => Date.now(),
      passedBotCheck,
      async send({ to, message }) {
        // For trying the pages on your own PC: show the email instead of sending it.
        if (env.PRINT_EMAILS === "true") {
          const local = ["localhost", "127.0.0.1"].includes(new URL(request.url).hostname);
          if (!local) throw new Error("PRINT_EMAILS only works on your own PC");
          const text = message.split("Content-Transfer-Encoding: base64\r\n\r\n")[1].split("\r\n--")[0];
          console.log(`Email to ${to}:\n${atob(text.replace(/\s/g, ""))}`);
          return;
        }
        const password = (env.GMAIL_APP_PASSWORD || "").replace(/\s/g, "");
        if (!password) throw new Error("GMAIL_APP_PASSWORD is not set");
        await sendOverGmail(connect, { username: env.GMAIL_USER, password, to, message });
      },
    });
  },
};

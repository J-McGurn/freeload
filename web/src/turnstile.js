const VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify";

/** True only if Cloudflare says this form was filled in by a person. Fails closed. */
export async function passedBotCheck(secret, response, fetcher = fetch) {
  if (!secret || !response) return false;
  try {
    const result = await fetcher(VERIFY_URL, {
      method: "POST",
      body: new URLSearchParams({ secret, response }),
    });
    return (await result.json()).success === true;
  } catch {
    return false;
  }
}

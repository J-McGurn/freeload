# Freeload signup pages

A Cloudflare Worker: signup, confirmation and unsubscribe, with the list in a D1
database. It sends the confirmation and welcome emails through Gmail. The daily
alerts are sent by the Python program, which asks the site who is due what.

## Test

Needs Node.js 22.13 or newer. Nothing is installed and nothing leaves your PC:

    cd web
    node --test

## Try it on your PC

Create `web/.dev.vars` (ignored by Git). The keys are Cloudflare's published
Turnstile test keys, and emails are printed in the terminal instead of sent:

    TURNSTILE_SITE_KEY=1x00000000000000000000AA
    TURNSTILE_SECRET=1x0000000000000000000000000000000AA
    PRINT_EMAILS=true
    API_KEY=any-local-value

Then, using wrangler 4.172.1 (newer releases need Node.js 22.19):

    npx wrangler@4.172.1 d1 execute freeload --local --file schema.sql
    npx wrangler@4.172.1 dev

## Deploy (not before 2.0 is ready)

1. `npx wrangler@4.172.1 d1 create freeload`, and put the id in `wrangler.toml`.
2. `npx wrangler@4.172.1 d1 execute freeload --remote --file schema.sql`
3. Create a Turnstile widget for the site's address. Put its site key in
   `wrangler.toml`.
4. `npx wrangler@4.172.1 deploy`
5. `npx wrangler@4.172.1 secret put TURNSTILE_SECRET`
6. `npx wrangler@4.172.1 secret put GMAIL_APP_PASSWORD`
7. `npx wrangler@4.172.1 secret put API_KEY`: a long random value.

## Connect the daily run

In the GitHub repository, under Actions settings:

- secret `SITE_API_KEY`: the same value as the site's `API_KEY`
- variable `SITE_URL`: the site's address, starting `https://`
- delete the `EMAIL_TO` secret, then sign up on the site like anyone else

Set any external scheduler to run **daily**. Each game is sent only once.

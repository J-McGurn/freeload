# Freeload website

A Cloudflare Worker: the homepage, signup, confirmation and unsubscribe, with the
list in a D1 database. The homepage and the free-to-play page show the games the
last daily run sent it. It sends the confirmation and welcome emails through Gmail. The daily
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

## Deploy

1. `npx wrangler@4.172.1 d1 create freeload`, and put the id in `wrangler.toml`.
2. `npx wrangler@4.172.1 d1 execute freeload --remote --file schema.sql`
3. Create a Turnstile widget for the site's address. Put its site key in
   `wrangler.toml`.
4. `npx wrangler@4.172.1 deploy`
5. `npx wrangler@4.172.1 secret put TURNSTILE_SECRET`
6. `npx wrangler@4.172.1 secret put GMAIL_APP_PASSWORD`
7. `npx wrangler@4.172.1 secret put API_KEY`: a long random value.

## Update

Merge into `main`. When anything in `web/` changes there,
[deploy.yml](../.github/workflows/deploy.yml) runs the tests, runs `schema.sql`
(which only adds what is missing) and deploys. Check that the run succeeded: if
it failed, the live site is behind `main`.

It needs two Actions secrets in the GitHub repository:

- `CLOUDFLARE_API_TOKEN`: made from Cloudflare's **Edit Cloudflare Workers**
  template, with **D1: Edit** added
- `CLOUDFLARE_ACCOUNT_ID`: your Cloudflare account ID

To deploy by hand instead, check out `main`, then run step 2 above and
`npx wrangler@4.172.1 deploy` from `web`.

## Connect the daily run

In the GitHub repository, under Actions settings:

- secret `SITE_API_KEY`: the same value as the site's `API_KEY`
- variable `SITE_URL`: the site's address, starting `https://`

Whoever runs it signs up on the site like anyone else.

Set any external scheduler to run **daily**. Each game is sent only once.

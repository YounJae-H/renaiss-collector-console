# Renaiss Guide Mini App Deployment

The first Renaiss Mini App release is the public, read-only Collector Guide.
It does not authenticate Telegram users, read collector data, open Campaign
Packs, or change operator settings.

Production guide:

```text
https://renaiss-collector-console.vercel.app/guide
```

## Vercel

1. Import `YounJae-H/renaiss-collector-console` from GitHub.
2. Select the Next.js framework preset.
3. Set Root Directory to `dashboard`.
4. Keep `main` as the production branch.
5. Keep the default build command and output directory.
6. Deploy without a database URL or bot token.

The public guide does not need database access. If the protected analytics
dashboard is enabled later, configure its password and session secret only in
Vercel's encrypted environment settings.

## Production Check

Open `https://renaiss-collector-console.vercel.app/guide` in a normal browser
before changing Telegram.
Confirm:

- the response uses HTTPS and returns status 200;
- English and Korean both render;
- Collector and Operator tabs work;
- all five fictional Slab Card images load from `/cards/`;
- a 375 px viewport has no horizontal overflow;
- the dashboard root remains protected.

Use the stable production URL reported by Vercel. Do not connect BotFather to
a preview deployment because preview URLs change between revisions.

## Telegram Menu Button

1. Open BotFather and select Renaiss Pack Bot.
2. Open the bot's menu-button settings.
3. Use `Collector Guide` as the menu-button label.
4. Paste the verified production `/guide` URL.
5. Save the setting and reopen the bot DM.
6. Test the Mini App on Telegram mobile and desktop.

The guide calls Telegram's presentation-only `ready()` and `expand()` methods
when the SDK is available. Direct browser access remains the fallback.

Use this exact BotFather URL:

```text
https://renaiss-collector-console.vercel.app/guide
```

## Security Boundary

This release is read-only. It does not use Telegram identity or `initData`.
Any future identity, Credit, collection, or operator feature must validate
`initData` on the server before trusting it and must add a separate permission
design.

Never configure a bot token or database URL in the public guide deployment.
Never paste tokens, Supabase credentials, passwords, private chat data, or logs
into Vercel forms, source files, documentation, or support messages.

## Rollback

If the production guide or Telegram QA fails:

1. restore the previous menu-button behavior in BotFather;
2. leave the production browser URL available for diagnosis;
3. fix and verify the deployment before reconnecting Telegram;
4. never switch the menu button to an unverified preview deployment.

Removing the menu-button URL does not affect the Telegram bot's existing text
commands, group workflows, or DM operator settings.

# Renaiss Security And Scope

## Secrets

Never commit or display:

- `.env`
- bot tokens
- database URLs
- dashboard session secrets
- private chat data
- raw logs that may contain credentials

Use `.env.example` and `dashboard/.env.example` as templates only.

Live runtime logs use a redacting formatter for Telegram token shapes and
PostgreSQL URLs. Logs remain ignored local files and must still never be added
to a submission repository.

## Database Scope

The dashboard defaults to built-in demo data. A live database is optional.

If live database mode is used, it must point to a dedicated Renaiss demo
database. It must not point to a private production community database.

The dashboard must not read a parent folder `.env`.

The live demo uses a Supabase project created only for Renaiss.
`configure_supabase.ps1` accepts the Session pooler URL through a hidden local
prompt, verifies it before writing, and stores it only in ignored Renaiss env
files. It must never receive the source bot's URL or password.

Use the Session pooler on port `5432` for the persistent Python and Next.js
processes. Supabase connections are encrypted with SSL.

The bot runtime scripts verify PID, process start time, and workspace metadata
before stopping anything. They must not be replaced with broad Python process
termination commands.

## Wallet Scope

BNB Chain wallet support is display-only:

- Store and show an address string.
- Validate that the address shape is plausible.
- Do not request private keys.
- Do not sign messages.
- Do not send transactions.
- Do not mint NFTs.

## Card And IP Scope

All cards are fictional Renaiss campaign cards.

Do not use:

- real trading-card screenshots
- third-party character art
- real card layout replicas
- real grading-company logos or marks
- claims of physical card custody
- claims of marketplace listing or ownership transfer

## Renaiss OS Index Scope

The dashboard may show a small Renaiss OS Index reference widget for public
market context.

Rules:

- Attribute it as `Source: Renaiss OS Index`.
- Treat API output as experimental.
- Keep it separate from fictional demo card drops.
- Fall back safely if the API is unavailable.

## Submission Boundary

The final submission should describe this as a Tool track MVP, not a finished
financial, custody, or minting product.

# Security

What this project protects, and what it deliberately doesn't. Read this before adding
security controls or flagging a security problem.

## What it is

A research framework and a card game. It is normally run by one person on their own
machine. The hosted game was retired on 2026-04-29, and no live service is known.
The repository is public.

## What matters, in order

1. **Secrets stay out of the repository.** That covers `.env`, database URLs, API tokens
   and invite codes. Anything committed here is public.
2. **Player data stays out of the repository.** Exports and database dumps from hosted
   play contain nicknames and comments. Keep them out of git.
3. **Results stay honest.** Unseeded randomness or altered fixtures would corrupt the
   research, which matters more here than most conventional threats.
4. **CI credentials.** Workflows hold a Claude token. Don't give workflows that run on
   untrusted pull requests or comments more permission than they have now.

## Local use: accepted risks

When the game runs on `127.0.0.1`, these are fine and need no fixing:

- Plain HTTP, and a session cookie without the `Secure` flag
- No rate limiting
- `ALLOWED_ORIGINS=*`
- A random `SECRET_KEY` on each start

Don't bind the server to a public interface in this configuration.

## Before hosting it again

These are known gaps in the current code. Fix them before exposing the game publicly:

- `POST /new` creates a player without an invite code, so the invite gate can be bypassed.
- `/play/<link_uuid>` works as the credential: anyone with the link can act as that player.
- An already redeemed invite code signs the holder in as the player who redeemed it.
- Nothing limits repeated guesses at `/enter-code`.
- The player cookie is not marked `Secure`.
- The page loads scripts from unpkg.com without integrity hashes. Host them locally or add hashes.
- `ALLOWED_ORIGINS` must be set to the real domain.

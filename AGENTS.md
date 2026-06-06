# General Advice

## Controllers

## Database

When using things that touch the database, prefer the ORM functions if possible (iceaxe select, update, etc). Also similar for ilike and manipulations on query building. ONLY if you have proven to yourself that it's not possible to do via our typehinted python helpers may you manually construct sql and query it through the sql function call via iceaxe. Write a comment if you do this justifying why you took that path and not the default one.

NEVER create an explicit `CREATE TABLE` - this should be handled only via migration files created via iceaxe. You may create these automatically however via `uv run migrate generate`.

# ء-حماية / e-Himaya — DMZ edge image: Caddy with the Coraza WAF and the OWASP Core Rule Set compiled in
# (docs/install-guide.md §20). The rules are inside the binary (@owasp_crs/...): nothing to download at run time.
FROM caddy:2.11-builder-alpine@sha256:86e132d1d6db8850352b2dbc15f82a4cb25363ac305ee41e11405873e5931f37 AS build
# coraza-caddy v2.6.2 embeds coraza-coreruleset v4 (CRS 4.x). Raise both together, then run §20.9 again.
RUN xcaddy build --with github.com/corazawaf/coraza-caddy/v2@v2.6.2

FROM caddy:2.11-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0
COPY --from=build /usr/bin/caddy /usr/bin/caddy
RUN caddy list-modules | grep -q '^http.handlers.waf$'

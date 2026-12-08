# gosu (the privilege-drop helper the postgres entrypoint runs) is rebuilt here with a patched Go toolchain: the copy in
# the official image is built with Go 1.24.6 and carries CVE-2025-68121 (crypto/tls). Pinned to gosu 1.19's commit.
# Drop this stage once the official postgres image ships a gosu built with Go >= 1.24.13.
FROM golang:1.27-bookworm@sha256:ce59b41415e2524ae99926fe1f37ce48ba8c194dcbd2a56a65436cdcefa2bd34 AS gosu
RUN CGO_ENABLED=0 GOBIN=/out go install -trimpath -ldflags '-d -w' \
      github.com/tianon/gosu@40506998e34a7a679e6dae41374c1b7aa37eb73f \
 && /out/gosu --version

# PostgreSQL 17 + PostGIS 3 + pgvector, from the official image and the PGDG repository it already configures.
FROM postgres:17-bookworm@sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7

COPY --from=gosu /out/gosu /usr/local/bin/gosu
RUN gosu nobody true

# postgresql-17 is listed so that apt raises the server to the minor release the PGDG extensions are built against:
# on 2026-11-12 (PostgreSQL 17.12 release day) PGDG published PostGIS and pgvector built for > 17.12 while the pinned
# image carries 17.11. A minor release keeps the data format.
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-17 postgresql-17-postgis-3 postgresql-17-pgvector \
 && rm -rf /var/lib/apt/lists/*

COPY ehimaya-roles.sh /usr/local/bin/ehimaya-roles.sh
# WAL archiving (phase 10 §2.1), switched on by the production compose file.
COPY ehimaya-archive-wal /usr/local/bin/ehimaya-archive-wal
COPY initdb/ /docker-entrypoint-initdb.d/
# Client authentication with the backup's replication connection (used by compose.prod.yml).
COPY pg_hba.conf /etc/postgresql/ehimaya_hba.conf
# The WAL archive and the backup metrics (compose.prod.yml volumes pgarchive and backupmetrics): a new volume takes the
# owner of the image directory it is mounted on, so the postgres user of the backup service can write there (without
# these, Docker creates both as root and the backup daemon stops on Permission denied). /metrics stays readable by the
# backup-metrics exporter (nobody).
RUN install -d -o postgres -g postgres -m 0700 /archive \
 && install -d -o postgres -g postgres -m 0755 /metrics

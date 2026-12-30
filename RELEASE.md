<p align="center">
  <img src="assets/peregrine-fiery-roaring.png" alt="peregrine" width="480">
</p>

# Releases

What changed in each version of Peregrine, newest first. Every version listed
here is on [PyPI](https://pypi.org/project/peregrine-server/) as
`peregrine-server`, and from 1.0.0 on also as a
[GitHub release](https://github.com/grepjava/peregrine/releases).

**Keeping this file.** A change someone using Peregrine would notice gets a
line under [Unreleased](#unreleased) in the commit that makes it. When a
version is cut, that section is renamed to the version and its date, a new
empty Unreleased section goes above it, and the GitHub release notes are taken
from it. [DEPLOY.md](DEPLOY.md) has the sequence. Dates are the day the
version reached PyPI, in UTC.

---

## Unreleased

---

## 1.2.1 — 2026-12-30

### Fixed

- A response sent before the whole request body had arrived could be lost to a
  connection reset: an application refusing an upload early, or Peregrine's own
  413 for a body over `--max-body`. Large and chunked uploads were the most
  exposed. Peregrine now closes its sending side and discards what the client
  is still sending, until the client closes, sends nothing for 2 seconds, or
  10 seconds have passed.

---

## 1.2.0 — 2026-10-21

### Added

- **Windows.** Peregrine runs natively on Windows 10 and later (x86-64), and
  PyPI has `win_amd64` wheels for CPython 3.11 to 3.15 and free-threaded 3.14t
  and 3.15t, carrying the Swift runtime and OpenSSL DLLs they need. Every
  option works. Workers are processes started afresh with the listener and
  the shared memory inherited, signals are console events (Ctrl-Break stops
  gracefully), and asyncio runs on its default Proactor loop.
  [CONFIG.md](CONFIG.md#windows) has what differs: no SIGHUP, HTTP/3 on one
  worker, and TLS, static files and QUIC sends without Linux's fast paths. The
  feature, HTTP/2, HTTP/3, WebSocket, WebTransport and upload suites pass
  natively there.
- Built on aviancore 0.8.0, which is what makes Windows possible. Nothing
  changes on Linux or macOS.

---

## 1.1.8 — 2026-10-21

### Added

- ASGI applications can send interim (1xx) responses before
  `http.response.start`, over HTTP/1.1, HTTP/2 and HTTP/3, while the request
  body is still arriving. `http.response.early_hint` (the ASGI extension)
  sends a 103 Early Hints; `http.response.informational`, which is
  Peregrine's own, sends any status from 102 to 199 with headers of the
  application's choosing, such as the 104 a resumable upload starts with.
  Both appear in `scope["extensions"]`, which HTTP/1.1 and HTTP/2 scopes now
  have. [README](README.md) has the detail.
- `peregrine.contrib.uploads`: resumable uploads (draft-ietf-httpbis-resumable-
  upload, interop version 9) in front of any ASGI application, the protocol
  Garuda's GarudaUploads serves. A client cut off mid-upload asks how much
  arrived and sends the rest, over HTTP/1.1, HTTP/2 or HTTP/3 and on any
  worker, and the application is called once with the whole body on disk.
  Limits, `Content-Digest` and `Repr-Digest`, expiry, the answer kept for a
  client that lost it, and an `on_create` hook for whose upload it is are
  covered; `scripts/upload-test.py` checks it end to end, 68 checks with two
  workers.
- Wheels for CPython 3.15 and free-threaded 3.15t, on Linux x86_64 and
  aarch64, so `pip install peregrine-server` on 3.15 no longer needs a Swift
  toolchain. CI runs the suites on both.

### Fixed

- HTTP/2 and HTTP/3: after the head of a 204, a 304, or a HEAD response that
  declares a length of 0, the empty `http.response.body` every ASGI
  application sends next raised `RuntimeError` in the application, though the
  client saw nothing wrong. Starlette's `Response(status_code=204)` sends
  exactly that. It is now accepted.
- WSGI: `start_response(status, headers, None)` could be called any number
  of times. An explicit `exc_info=None` now counts as leaving it out, as it
  does in `wsgiref`, so a second call raises `RuntimeError`.
- With `--max-header-size` above 64 KiB, an escaped request path longer than
  64 KiB reached the application undecoded in `scope["path"]` and
  `PATH_INFO`. The decode buffer now grows with the head limit.
- HTTP/2: WSGI request bodies never gave back flow-control window, inline or
  pooled. An upload larger than the stream window (256 KiB) stopped at the
  window and was never answered, and once a connection had carried 256 KiB
  of WSGI request bodies in total, every later upload on it stalled: the
  65th 4 KiB POST on one connection never completed. WSGI reads nothing
  until the body is whole, so the window is now refreshed as the bytes
  arrive, still bounded by `--max-body`. On the benchmark machine, 4 KiB
  WSGI POSTs over HTTP/2 went from about 12,000 client errors per 10 s
  round to none, and throughput rose 8%.
- HTTP/2: padded DATA frames used up stream window that was never given back.
  A client could stall a stream with padding alone. The padding is now
  credited back at once.
- HTTP/3: request body credit followed arrival rather than the application,
  so an ASGI application that was slow to read, or never read, let a client
  send its whole body (up to `--max-body`) into memory. Unread DATA now stays
  in the QUIC stream once the high-water mark is buffered, holding the window
  shut until the application reads, as on HTTP/1.1 and HTTP/2.
- WSGI over HTTP/2 and HTTP/3: a response iterator was pulled to the end
  however far the client had fallen behind, so a client that stopped
  reading made the worker buffer the whole body (the full 16 MiB in a test
  where the client granted no window). An inline iterator is now parked
  while its stream is backed up past the write high-water mark (512 KiB)
  and resumes when the stream drains; other requests on the worker are
  served meanwhile. The legacy `write()` callable is not covered, since it
  runs inside the application call.
- WSGI over HTTP/2 with `--wsgi-threads`: a response that backed up past
  the write high-water mark never resumed, because a stream has no socket
  to wait on, so a slow reader stalled it for good. Over HTTP/3 the pool
  checked a buffer that is always empty and never applied backpressure at
  all. Both now pause and resume on the stream's real backlog.
- `peregrine.webtransport`: a session kept every stream it had ever carried,
  so a long-lived session grew with its lifetime stream count. A stream is
  now forgotten once its end has been read and it is no longer writable.
  References the application holds keep working.
- `peregrine.contrib.uploads`: the completion answer was remembered only
  after its last byte was sent, so a client that disconnected during that
  send could not get it back, though `on_complete` had already run. It is
  now remembered just before the last send.

### Changed

- `--cache-size` with `--compress`: a cached response was compressed again
  for every client that accepted a coding. Each worker now keeps the
  compressed form beside the body it came from, and uses it only while the
  cached body is byte-for-byte the same, so expiry and invalidation behave
  as before. On the benchmark machine (2 workers, gzip), cached hits on
  highly compressible text went from 43,500 to 158,000 requests/s at 4 KiB,
  6,200 to 107,000 at 64 KiB, and 15,600 to 111,000 at 16 KiB over HTTP/2;
  uncompressed hits are unchanged. Less compressible bodies gain less, but
  the per-hit compression is gone either way. It costs at most an eighth of
  `--cache-size`, up to 8 MiB, per worker.

---

## 1.1.7 — 2026-09-20

### Changed

- **TLS is BoringSSL's now.** The record layer and the handshake are built
  against a copy of BoringSSL vendored inside
  [aviancore](https://github.com/grepjava/aviancore); `avian_crypto.c`, ACME
  and QUIC's primitives still call OpenSSL, which is still linked and still
  required.

  Measured here on one worker serving `--static-dir`, against the same server
  built on OpenSSL, over seven rotated rounds:

  | | throughput | CPU per GiB |
  |---|---|---|
  | HTTPS/1.1, 64 KiB | +23.5% | −19.4% |
  | HTTPS/1.1, 1 MiB | +31.1% | −22.9% |
  | HTTPS/1.1, 16 MiB | +30.8% | −22.8% |
  | HTTP/2, 64 KiB | +44.8% | −30.8% |
  | HTTP/2, 1 MiB | +44.2% | −31.0% |
  | HTTP/2, 16 MiB | +35.3% | −25.8% |

  A connection that handshakes once per request gains more: **+75%
  throughput at 44.6% less CPU a request**, across five alternating pairs.
  That one is conservative — the certificate is RSA-2048, whose signing cost
  dilutes the difference between the two libraries.

  Two consequences worth reading before upgrading:

  - `--ktls` no longer does anything (below).
  - **A BoringSSL security fix now reaches you only through a Peregrine
    release**, because the copy is compiled into the wheel rather than taken
    from the system. [DEPLOY.md](DEPLOY.md) records how that is signalled, and
    that no automated advisory feed exists.
  - **The wheels carry it, so they are larger**: 10.5 MB against 1.1.5's
    5.9 MB on x86_64. The sdist is unchanged at 1.7 MB, because it fetches
    aviancore at build time rather than carrying it; what grew there is the
    build, from 51 s to 96 s at the same 411 MB peak.

- `--ktls` is accepted and ignored. BoringSSL has no kernel TLS, so every
  build encrypts in the process; the flag still parses and still says so at
  start-up, so an existing command line keeps working.

  What that costs, stated as measured: against OpenSSL **with** `--ktls`,
  BoringSSL is ahead at 64 KiB, and at 1 MiB and 16 MiB the difference is
  inside the run-to-run variation of the machine it was measured on — so no
  magnitude is given, because five attempts produced five different ones. The
  loss is HTTPS/1.1-only: `--ktls` never helped HTTP/2, which has to frame its
  bytes and so cannot use `sendfile(2)` at all, and h2 measured consistently
  worse with the flag than without it. [CONFIG.md](CONFIG.md) has the detail.

- Peregrine now asks for aviancore with `.upToNextMinor` rather than `from:`.
  `from: "0.1.1"` meant ">= 0.1.1, < 1.0.0", so a source build of 1.1.6 made
  after aviancore 0.7.0 was tagged silently compiled against a **different TLS
  library** than its release notes describe. Since the sdist compiles
  aviancore on the installing machine, that was a live hazard rather than a
  theoretical one. A `0.7.x` patch — how a BoringSSL fix arrives — is still
  picked up without a Peregrine change; `0.8.0` is not.

### Added

- `scripts/resumption-test.sh`: TLS session resumption, for TLS 1.3 and 1.2 —
  7 checks, needing only `openssl` and the server. Peregrine's suites asserted
  nothing about resumption before this, which is why they stayed green through
  a BoringSSL ticket-timing change that aviancore's own checks caught.

### Fixed

- WebSocket: close code 1004, which RFC 6455 reserves, was accepted. A client
  close frame carrying it now fails the connection with 1002, and an
  application closing with it sends 1000 instead (aviancore 0.1.1).

---

## 1.1.6 — 2026-09-17

Tagged and released on GitHub; not uploaded to PyPI.

### Changed

- The protocol and systems layers moved to
  [aviancore](https://github.com/grepjava/aviancore), a package shared with
  Garuda. Building from source, including from the sdist, now fetches it from
  GitHub. The C functions are named `av_`, and `PEREGRINE_UDP_GSO` and
  `PEREGRINE_NO_OPENAT2` are now `AVIAN_UDP_GSO` and `AVIAN_NO_OPENAT2`.

### Fixed

- A QUIC stream reset before it had sent anything could be forgotten before its
  RESET_STREAM went out, keeping its stream credit until the connection closed.

- `--cache-size`: a response that says `Vary: Accept-Encoding` was served to
  every client, whatever Accept-Encoding it sent. A copy of one is now served
  only to requests that send the same Accept-Encoding as the request it
  answered; any other reaches the application, and its response takes the
  copy's place.
- `--cache-size`: a request's own `Cache-Control: max-age` was ignored unless
  it was 0, so a client asking for a copy no more than a second old could be
  given one 30 seconds old. A request's `max-age` and `min-fresh` now limit
  the copy it is answered with, and one that does not qualify reaches the
  application.
- `--static-dir`: a mount at `/`, or at any prefix ending in a slash, served
  nothing, and every request under it went to the application.
- `--root-path`: the prefix was matched before the path was percent-decoded,
  so `/%61pi/users` under `--root-path /api` reached the application as
  `/api/users` rather than `/users`. It is now matched against the decoded
  path, over ASGI and WSGI alike; ASGI's `raw_path` still has the target as it
  came.

---

## 1.1.5 — 2026-09-14

### Fixed

- `--cache-size`: a worker that stalled for more than two seconds part way
  through storing a response could have its slot taken over, then finish
  writing over the entry that replaced it: one response's status served with
  another's body. A slot now stays with its writer for as long as that process
  exists.
- `--cache-size`: a response that changed size could be answered with an older
  copy kept in a slot of another size, or have that older copy come back after
  the newer one expired or was evicted, including one that finished being
  written only after the newer copy had gone. Once a newer response has been
  stored, an older one is not served again.
- `--cache-size`: a successful POST, PUT, PATCH or DELETE retires what is cached
  for its URL, as RFC 9111 requires, and a GET that was still being answered
  when the change was made is not stored. Until now a GET was answered with the
  response from before the change until that copy expired.
- `--cache-size`: a response's `Age`, its `Date` and the time the application
  took to produce it count against its lifetime. A response already two minutes
  old with `max-age=60` was kept for a minute and served with `Age: 0`.
- `--cache-size`: a request with `If-Match`, `If-Unmodified-Since` or `If-Range`
  goes to the application, the only one that can evaluate it, instead of being
  answered with a cached 200. One with `If-None-Match` or `If-Modified-Since`
  that the cached copy satisfies is answered `304 Not Modified` from the cache
  instead of 200.
- A 204, or any 1xx, no longer gets `Content-Length: 0`, which RFC 9110 forbids,
  and a 304's `Content-Length` is no longer rewritten to 0: the application's
  is kept, or none is sent. This applies with or without `--cache-size`, to
  ASGI and WSGI over HTTP/1.1, HTTP/2 and HTTP/3.
- A request header sent on more than one line is read as one list, as RFC 9110
  says, where only one line was read before. This covers `X-Forwarded-For`
  behind `--forwarded-allow-ips`, `Accept-Encoding`, and `If-None-Match` for
  `--static-dir` and `--cache-size`. With two `X-Forwarded-For` lines, the
  client could resolve to a trusted proxy's address; with two `If-None-Match`
  lines, a client could be sent a whole response it already had.
- `--static-dir` answers a request whose `If-Match` names no current tag with
  `412 Precondition Failed`, as RFC 9110 requires, instead of sending the file.
- WebSocket: a frame whose length is encoded in more bytes than it needs is
  refused as a protocol error (RFC 6455 section 5.2).
- `--root-path` comes off a request's path only when the path is under it:
  the prefix itself, or the prefix followed by `/`. As many characters as the
  prefix had were cut from every path, so under `--root-path /api` a request
  for `/users` (behind a proxy that had already removed the prefix) reached the
  application as `rs`, and `/apis` as `s`. This applies to ASGI `path` and
  WSGI `PATH_INFO` alike.
- `--compress`: a strong `ETag` on a response the server compresses is sent
  weak (`W/"v1"`), with or without `--cache-size`, over HTTP/1.1, HTTP/2 and
  HTTP/3. The plain and compressed bodies were both sent with the
  application's strong tag, which RFC 9110 says must tell different bytes
  apart. `If-None-Match` still matches the weak tag.
- `--cache-size` with `--compress`: a `304` answered from the cache carries
  the `Vary: Accept-Encoding` its `200` has. The server added that `Vary` when
  sending the `200`, and dropped it from the `304`.
- HTTP/2: a SETTINGS frame that changes `INITIAL_WINDOW_SIZE` more than once
  applies every change to the streams already open, in order. Only the last
  change was applied, so a response could stall with window to spare, or be
  sent past the window the client had set.
- `--free-threaded` with more than one worker no longer hangs at start-up when
  the GIL is enabled (`PYTHON_GIL=1`, or an extension module that turns it back
  on) and the application's lifespan `startup` awaits anything. A worker waiting
  its turn to run `startup` held the GIL, which the worker already inside
  `startup` needed back to finish.

### Documentation

- `BENCHMARKS.md` is replaced by one session on this build: the suite's raw
  ASGI and WSGI, FastAPI and Django entries on Peregrine, Flask and BlackSheep
  on Peregrine, and Elysia on Bun, with a worker per CPU and the suite's
  current load command, which ramps to 500,000 requests a second.
  `benchmarks/frameworks.sh` gains `SOURCES=upstream`, `AGG=mean`, `RATE` and
  the `asgi`, `wsgi` and `django` frameworks; the suite's sources are in
  `benchmarks/web-frameworks/`.
- The README leads with those results: its headline, chart and Numbers section
  show the suite's entries on Peregrine with a worker per CPU, and FastAPI and
  Django on Peregrine beside uvicorn and gunicorn in the suite's published
  results, in place of the one-worker comparison measured on 1.1.1.

---

## 1.1.4 — 2026-09-14

### Changed

- Wheels are built for Linux aarch64 as well as x86_64, and tagged
  `manylinux_2_35` rather than `manylinux_2_39`. `pip install` now takes a
  wheel instead of compiling on Debian 12, Ubuntu 22.04, the official
  `python:*-slim` images and ARM machines. Before a release, each wheel is
  installed into `python:*-slim-bookworm` and has to serve a request.

### Documentation

- The README opens with the results, a chart of them and a table translating
  uvicorn and gunicorn options. Its usage block lists `--ktls`,
  `--acme-directory`, `--acme-ca-bundle`, `--cache-size`,
  `--cache-max-object`, `--cache-ttl-max`, `--trace-context` and `--version`,
  which it had been missing.
- A LICENSE file, for the MIT license `pyproject.toml` already declared, and
  PyPI classifiers, keywords and project links.

---

## 1.1.3 — 2026-09-14

### Fixed

- An ASGI application's `send` or `receive` used after its request had ended,
  by a task the request started, no longer reaches the next request on the
  same keep-alive connection. A late `send` could deliver its response in
  place of the next request's, and a late `receive` could take that request's
  body. A late `send` now raises `RuntimeError` while the connection is open,
  as it already did before another request had started, and returns quietly
  once the connection has closed. A late `receive` says `http.disconnect`.
  uvicorn behaves the same way.
- An HTTP/2 request that ends with a trailer section is held to its
  `content-length`, as one ending on a DATA frame already was. A body shorter
  or longer than declared reached the application as if it were whole; the
  stream is now reset with `PROTOCOL_ERROR` (RFC 9113 section 8.1.1). HTTP/3
  already checked this. A request whose trailers arrive after its response
  has finished also closes its stream at once, rather than holding it open
  until the request timeout.
- The ETag of a static file changes when the file is rewritten at the same
  size within one second. It was built from the modification time in whole
  seconds, so a client holding the old tag could be told 304 Not Modified for
  content it had never received. It now uses nanoseconds, which also means
  every static ETag changes once on upgrading: clients revalidate each file
  one time.

### Changed

- `await send()` in an ASGI application finishes without creating a
  `StopIteration` exception. On one worker, a raw ASGI application went from
  116,099 to 118,728 req/s at 2.4 % less server CPU per request (six
  interleaved rounds, `benchmarks/turbo_ab.sh`); FastAPI, whose own code is
  most of each request, was unchanged within noise.

### Documentation

- `BENCHMARKS.md` adds BlackSheep and a closed-loop capacity run past the
  ramp's ceiling, what a response body costs by size, where a request's server
  CPU goes, how many system calls a request makes (and why an io_uring backend
  was not built), and eager task start, measured twice and not kept.
- New harnesses in `benchmarks/`: `turbo_ab.sh` (two builds A/B, server CPU
  per request), `asgi_overhead.py`, `body_sizes.sh`, `syscalls.sh` and
  `eagercmp.sh` (two builds by connection count). `frameworks.sh` can run a
  closed loop.

---

## 1.1.2 — 2026-09-13

Tagged and released on GitHub only. It never went to PyPI; its changes
reached PyPI in 1.1.3.

### New options

- `--trace-context`: a request's W3C `traceparent`, its trace ID and parent
  span ID, recorded in the access log. Never generated, and never changed on
  its way to the application.
- `--cache-size`, `--cache-max-object`, `--cache-ttl-max`: a response cache
  shared by every worker, for GET responses the application marks fresh with
  `s-maxage` or `max-age`. Requests with credentials or cookies, and responses
  that set cookies or are private, are never cached.
- `--ktls`: the Linux kernel encrypts TLS, so `--static-dir` files go out with
  sendfile over HTTPS as they do in the clear. On one worker, HTTPS static
  files went from 1485 to 2172 MiB/s (1 MiB) and 1384 to 2206 MiB/s (16 MiB),
  at about a third less CPU per GiB. Needs the kernel's `tls` module.

### Changed

- `--reload` notices a save within a few tens of milliseconds, woken by
  inotify on Linux and kqueue on macOS instead of waiting for the next scan.
  The scan every `--reload-interval` stays, for filesystems that send no
  notification.

### Documentation

- `RELEASE.md` records what changed in every version, linked from the README.
- `BENCHMARKS.md` measures this build, with the response cache, Elysia on Bun
  as a reference, and `--ktls` static files. `benchmarks/frameworks.sh` can run
  the suite's `javascript/elysia-bun` entry and take another checkout's
  extension module or extra server flags.

---

## 1.1.1 — 2026-09-13

Tag `v1.1.1` on `e2d49f6`. The server is unchanged from 1.1.0.

### Fixed

- The links in the project description on PyPI work. The README linked to the
  other guides by paths relative to the repository, which GitHub resolves and
  PyPI does not; they are full URLs now.

### Changed

- A new logo in the README and every guide.

---

## 1.1.0 — 2026-09-13

Tag `v1.1.0` on `a99b35e`.

### The server runs inside your Python

- `pip install peregrine-server` installs the server as `peregrine._native`, a
  CPython extension module that the `peregrine` command loads into the
  interpreter it was installed into. Before, it was a standalone executable
  embedding `libpython`. The command and its options are unchanged.
- Framework code runs 10–16 % faster that way, inside a distribution `python3`
  rather than a shared `libpython`.
- Wheels for CPython 3.11, 3.12, 3.13, 3.14 and free-threaded 3.14t on Linux
  (`manylinux_2_39_x86_64`).
- Server processes are named `peregrine`, so `top`, `pgrep` and `pkill` find
  them.
- `PEREGRINE_BUILD=binary` still builds the standalone executable, and
  `swift build` still produces it for development.
- The Docker image builds the extension module: copy its `/usr/local`, or
  `pip install` the wheel it exports.

### Faster

- Responses leave in batches instead of one write each: FastAPI 1.8× and
  Flask 1.5× on one worker, before the extension module added its share.
- Static files 73 % faster: one kernel walk per path, one write per small
  file.
- HTTP/3 downloads cost half the CPU. The QUIC congestion window is enforced
  (it was sending 17× what it needed), and datagrams go out in runs with UDP
  GSO.
- One worker on a 4-core machine, FastAPI at 64 / 256 / 512 connections:
  24,672 / 24,117 / 24,320 requests a second, against 17,504 / 15,544 / 15,114
  for uvicorn. Method, the other servers, Flask, and why these figures are not
  comparable with the ones the-benchmarker/web-frameworks publishes:
  [BENCHMARKS.md](BENCHMARKS.md).

### New options

- `--compress`, `--compress-static`: br, zstd or gzip, as the client accepts.
- `--rate-limit`, `--rate-limit-burst`: per client, shared by every worker.
- `--static-dir PREFIX=DIR`: files served by the server, with `sendfile`.
- `--acme-domain`: certificates from Let's Encrypt, renewed automatically.
- Several certificates on one listener, chosen by SNI.
- `--redirect-http`, `--hsts`.
- `--drain-delay`: keep serving while a load balancer catches up on SIGTERM.
- `--health-check-path`: a liveness probe answered without the application.
- `--request-id`, `--request-start-header`.
- `--ws-compress`: WebSocket permessage-deflate.
- `peregrine.logging`: Python logging into the server log.

### Fixed

- A worker could spin at 100 % CPU, ignoring SIGTERM, after a WebTransport or
  WebSocket connection closed under a running session.
- A shutdown signal arriving while a worker was starting was lost.
- A reload hands each worker over to its replacement, waits for the
  replacement to be serving before retiring the old one, and works under every
  execution model, so SIGHUP always reloads.
- `peregrine_workers` reported twice the worker count.
- With every waiting place on the metrics port taken, a new scrape was
  answered before its request had arrived and could lose its response to a
  reset. The one that has waited longest gives up its place instead.
- The rate limiter and the ACME client build on macOS.

### Documentation

- The guides focus on FastAPI (ASGI) and Flask (WSGI).
- [INSTALLATION.md](INSTALLATION.md) covers the extension module, wheels and
  free-threaded builds; [DEPLOY.md](DEPLOY.md) covers how a release reaches
  PyPI.

---

## 1.0.0 — 2026-09-11

Tag `v1.0.0` on `38b4fd7`.

- Relocatable Linux wheels: the server executable with the Swift runtime
  vendored beside it, using the `libpython` of the interpreter that installs
  it. Built by the Wheels workflow, one wheel per interpreter.
- PyPI classifier Production/Stable.
- The benchmark figures measured again on the tree as released.
- The documentation uses the cursive logo.

---

## 0.8.0 — 2026-09-11

The first version on PyPI, as an sdist only: `pip install` compiled it, and
needed Swift. No tag.

- A Python ASGI and WSGI server written in Swift, in the same process as
  CPython.
- HTTP/1.1; HTTP/2 over TLS, with ALPN choosing it; HTTP/3 over a QUIC stack of
  its own, advertised with Alt-Svc; WebSocket; WebTransport over HTTP/3.
- WSGI over HTTP/2 and HTTP/3 as well as HTTP/1.1, with response blocks sent
  as the application produces them.
- `--free-threaded`: workers share one interpreter on a GIL-free CPython, with
  the ASGI lifespan run per worker loop.
- Prometheus metrics on a port of their own; access logs in JSON on request.
- Framing enforced rather than trusted: Transfer-Encoding parsed as a coding
  list, a second Host refused, chunked trailers bounded like the head.
- Peers charged for the HTTP/2 and HTTP/3 streams they cancel, and a QUIC
  address believed only once a packet from it decrypts.
- The parsers that read from the network are fuzzed.
- A Dockerfile that builds the server inside the CPython it serves.

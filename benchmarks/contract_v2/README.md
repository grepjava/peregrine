# v2 scenario applications

Applications for the six-route [v2 scenario](https://github.com/the-benchmarker/web-frameworks/blob/develop/SCENARIO.md)
of the-benchmarker/web-frameworks. `benchmarks/contract/` keeps the v1 ones.

`asgi.py`, `fastapi_app.py`, `flask_app.py`, `blacksheep_app.py` and
`benchmark.py` are the suite's `python/peregrine`, `python/*-peregrine` and
`python/.libs/benchmark.py`, unchanged, from
[#11157](https://github.com/the-benchmarker/web-frameworks/pull/11157) (21941be),
not yet merged when they were copied. `django_app.py` is its `django-peregrine`
entry in one module. `wsgi.py` is ours; the suite has no raw WSGI entry.

```bash
SOURCES=v2 ROUTE=upload FRAMEWORKS="asgi wsgi fastapi" SERVERS=peregrine-ext \
    bash benchmarks/frameworks.sh
```

`ROUTE` is `index` (`GET /`), `create` (`POST /user`), `user`, `serialization`,
`deserialization` or `upload`. The suite ranks by `index` and `create` alone
until every implementation is on v2.

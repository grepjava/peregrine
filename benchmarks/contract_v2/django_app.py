"""The suite's python/django-peregrine entry in one module: settings, views, urls and wsgi."""

import io
import logging

import django
from django.conf import settings
from django.core.handlers.asgi import ASGIHandler
from django.core.handlers.wsgi import WSGIHandler
from django.urls import path

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from benchmark import (
    compute_upload, is_json_media_type, is_multipart_form_data,
    media_type, parse_multipart_file, parse_serialization_query,
    validate_boundary, validate_deserialization, validate_user_id,
)

logging.disable(logging.CRITICAL)

if not settings.configured:
    settings.configure(
        DEBUG=False,
        SECRET_KEY="bench",
        ROOT_URLCONF=__name__,
        ALLOWED_HOSTS=["*"],
        MIDDLEWARE=[],
        INSTALLED_APPS=[],
        USE_I18N=False,
        USE_TZ=False,
    )
    django.setup()


@require_GET
def index(request: HttpRequest) -> HttpResponse:
    return HttpResponse(status=200)

@require_GET
def user_info(request: HttpRequest, user_id: str) -> HttpResponse:
    result = validate_user_id(user_id)
    if result is None:
        return HttpResponse(status=400)
    return JsonResponse(result)

@require_POST
def user(request: HttpRequest) -> HttpResponse:
    return HttpResponse(status=200)

@require_GET
def serialization(request: HttpRequest) -> HttpResponse:
    result = parse_serialization_query(request.GET)
    if result is None:
        return HttpResponse(status=400)
    return JsonResponse(result, safe=False)

@require_POST
def deserialization(request: HttpRequest) -> HttpResponse:
    mt = media_type(request.headers.get("Content-Type"))
    if not is_json_media_type(mt):
        return HttpResponse(status=415)
    if request.GET:
        return HttpResponse(status=400)
    result = validate_deserialization(request.body)
    if result is None:
        return HttpResponse(status=400)
    return JsonResponse(result)

@require_POST
def upload(request: HttpRequest) -> HttpResponse:
    ct = request.headers.get("Content-Type", "")
    if not is_multipart_form_data(media_type(ct)):
        return HttpResponse(status=415)
    boundary = validate_boundary(ct)
    if boundary is None:
        return HttpResponse(status=400)
    # Parse the raw body: Django's multipart parser needs Content-Length
    # (chunked bodies yield no files) and mis-splits boundary-like data.
    data = parse_multipart_file(request.body, boundary)
    if data is None:
        return HttpResponse(status=400)
    return JsonResponse(compute_upload(data))


urlpatterns = [
    path("", index),
    path("user/<str:user_id>", user_info),
    path("user", user),
    path("serialization", serialization),
    path("deserialization", deserialization),
    path("upload", upload),
]

_django_app = WSGIHandler()
app = ASGIHandler()


def application(environ, start_response):
    if not environ.get("CONTENT_LENGTH") and environ.get("REQUEST_METHOD") == "POST":
        body = environ["wsgi.input"].read()
        environ["wsgi.input"] = io.BytesIO(body)
        environ["CONTENT_LENGTH"] = str(len(body))
    return _django_app(environ, start_response)

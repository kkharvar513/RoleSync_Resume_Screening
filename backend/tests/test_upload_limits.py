import asyncio

from app.main import UploadBodySizeLimitMiddleware


def test_upload_middleware_limits_streaming_request_body():
    app_called = False
    messages = [
        {"type": "http.request", "body": b"xxxx", "more_body": True},
        {"type": "http.request", "body": b"x", "more_body": False},
    ]
    responses = []

    async def receive():
        return messages.pop(0)

    async def send(message):
        responses.append(message)

    async def downstream(_scope, limited_receive, _send):
        nonlocal app_called
        app_called = True
        while True:
            message = await limited_receive()
            if not message.get("more_body"):
                return

    middleware = UploadBodySizeLimitMiddleware(downstream, max_bytes=4)
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/resumes/upload",
        "headers": [],
    }

    asyncio.run(middleware(scope, receive, send))

    assert app_called
    assert responses[0]["status"] == 413
    assert b"BATCH_TOO_LARGE" in responses[1]["body"]

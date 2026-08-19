import logging

from fastapi import Request
from uvicorn.logging import DefaultFormatter


def setup_logger():
    log_format = "%(levelprefix)s %(message)s"
    formatter = DefaultFormatter(log_format)

    app_logger = logging.getLogger("dms_app")
    app_logger.setLevel(logging.INFO)

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)

    app_logger.handlers.clear()
    app_logger.addHandler(handler)
    app_logger.propagate = False

    return app_logger


def get_logger(request: Request):
    return request.app.state.logger

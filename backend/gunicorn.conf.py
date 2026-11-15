import logging


class WorkerSafeFormatter(logging.Formatter):
    def format(self, record):
        return f"{record.levelname} HTTP worker event"


workers = 1
threads = 2
# Django alone applies the explicit peer-CIDR trust policy; do not trust headers twice.
forwarded_allow_ips = ""
accesslog = None
errorlog = "-"
capture_output = False
logconfig_dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"safe": {"()": WorkerSafeFormatter}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "safe"}},
    "loggers": {"gunicorn.error": {"handlers": ["console"], "propagate": False}},
}

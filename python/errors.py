"""What can go wrong, as types. Each knows its HTTP status and what to tell the user."""


class VisionError(Exception):
    status = 502
    code = "vision_failed"
    message = "I couldn't understand the picture. Please try again."

    def __init__(self, detail: str = ""):
        # `detail` is for the log only; users hear `message`
        super().__init__(detail or self.message)


class NotConfigured(VisionError):
    status = 503
    code = "not_configured"
    message = "The vision service isn't set up. Add a valid GEMINI_API_KEY in python/.env."


class Busy(VisionError):
    status = 503
    code = "busy"
    message = "The vision service is busy right now. Please try again in a minute."


class LimitReached(Busy):
    code = "limit_reached"
    message = "The free limit of the vision service is used up for now. Please try again later."


class TimedOut(VisionError):
    status = 504
    code = "timed_out"
    message = "The vision service took too long. Please try again."


class BadRequest(VisionError):
    status = 400
    code = "bad_request"

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class ForeignSite(BadRequest):
    status = 403
    code = "foreign_site"


class TooManyRequests(BadRequest):
    status = 429
    code = "too_many_requests"

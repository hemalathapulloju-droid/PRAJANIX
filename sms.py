import logging
logger = logging.getLogger("prajanix.sms")


def console_sms(mobile, message):
    """Development SMS backend: prints to the server log. Replace via SMS_BACKEND setting."""
    logger.info("SMS to %s: %s", mobile, message)

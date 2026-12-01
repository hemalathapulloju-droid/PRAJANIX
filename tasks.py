from celery import shared_task


@shared_task
def expire_payments():
    from .payments import expire_stale
    return expire_stale()


@shared_task
def expire_tokens():
    from .services import expire_old_tokens
    return expire_old_tokens()

"""Localized mutation outcomes without converting cancellation into a response."""

from collections.abc import Awaitable, Callable
from functools import wraps
from inspect import signature
from typing import ParamSpec

from aiogram.types import CallbackQuery, Message
from sqlalchemy.exc import SQLAlchemyError

from src.db.mutation_session import CommitOutcomeUnknownError
from src.locales import t
from src.services.domains import WhoisIntentConfigurationError
from src.services.webapp_wishlist import WishlistQueueError

P = ParamSpec("P")


def whois_write_errors(handler: Callable[P, Awaitable[None]]) -> Callable[P, Awaitable[None]]:
    """Keep handler signatures for aiogram/callback DI and autospec callers."""

    @wraps(handler)
    async def wrapped(*args: P.args, **kwargs: P.kwargs) -> None:
        try:
            await handler(*args, **kwargs)
        except (
            CommitOutcomeUnknownError,
            WhoisIntentConfigurationError,
            WishlistQueueError,
            SQLAlchemyError,
        ) as error:
            arguments = signature(handler).bind(*args, **kwargs).arguments
            lang = arguments.get("lang", "en")
            key = (
                "errors.commit_unknown"
                if isinstance(error, CommitOutcomeUnknownError)
                else "errors.write_unavailable"
            )
            text = t(key, lang)
            for value in arguments.values():
                if isinstance(value, CallbackQuery):
                    if isinstance(value.message, Message):
                        await value.message.answer(text)
                    else:
                        await value.answer(text, show_alert=True)
                    return
                if isinstance(value, Message):
                    await value.answer(text)
                    return
            raise

    return wrapped

class SourceError(Exception):
    """Источник недоступен или вернул непригодный ответ."""


class Stopped(Exception):
    """Поиск остановлен пользователем."""

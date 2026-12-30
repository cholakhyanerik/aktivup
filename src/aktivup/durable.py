"""База в Cloudflare: те же вызовы, что у sqlite3, поверх ctx.storage из Durable Object.

Самой среды Cloudflare здесь нет, только её объект storage, поэтому модуль проверяют обычные тесты.
"""

import sqlite3


class Row(tuple):
    """Строка ответа: поля и по имени, и по номеру, как у sqlite3.Row."""

    def __new__(cls, places: dict[str, int], values: list):
        row = super().__new__(cls, values)
        row.places = places
        return row

    def keys(self):
        return self.places.keys()

    def __getitem__(self, key):
        return super().__getitem__(self.places[key] if isinstance(key, str) else key)


class Cursor:
    def __init__(self, rows: list[Row]):
        self._rows = iter(rows)

    def __iter__(self):
        return self._rows

    def fetchone(self) -> Row | None:
        return next(self._rows, None)

    def fetchall(self) -> list[Row]:
        return list(self._rows)


class Database:
    """Умеет ровно то, что нужно сайту. Внешние ключи в Durable Object включены всегда."""

    def __init__(self, storage, failure: type[Exception]):
        """failure: чем storage сообщает об ошибке. Сайт ждёт ошибки sqlite3, например в /healthz."""
        self._storage, self._failure = storage, failure

    def execute(self, query: str, values=()) -> Cursor:
        # True Cloudflare записывает текстом 'true', а для SQLite это не истина: скрытый поход увидели бы все
        plain = (int(value) if isinstance(value, bool) else value for value in values)
        try:
            answer = self._storage.sql.exec(query, *plain)
            places = {name: place for place, name in enumerate(answer.columnNames)}
            return Cursor([Row(places, row) for row in answer.raw().toArray()])
        except self._failure as error:
            raise sqlite3.OperationalError(str(error)) from error

    executescript = execute  # несколько команд подряд storage принимает и так

    def atomic(self, work):
        """Вызывает work и пишет всё или ничего. Другой запрос в это время не выполняется."""
        result = None

        def run():  # результат не отдаём через JavaScript: там он стал бы другим объектом
            nonlocal result
            result = work()

        self._storage.transactionSync(run)
        return result

    def probe(self, query: str) -> None:
        self.execute(query)

    def compact(self) -> None:
        """Файл базы в Cloudflare никому не виден, и VACUUM там запрещён."""

    def close(self) -> None:
        """База открыта, пока живёт Durable Object: после запроса закрывать нечего."""

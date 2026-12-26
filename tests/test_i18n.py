import pytest

from aktivup import i18n


def trip(start, end=None):
    return {"date_from": start, "date_to": end}


@pytest.mark.parametrize(
    "n, word", [(1, "место"), (2, "места"), (5, "мест"), (11, "мест"), (21, "место"), (112, "мест")]
)
def test_russian_plural(n, word):
    assert i18n.spots(n, "ru") == f"{n}\u00a0{word}"


@pytest.mark.parametrize(
    "start, end, text",
    [
        ("2027-04-01", "2027-04-13", "1–13 апреля"),
        ("2027-05-29", "2027-06-01", "29 мая – 1 июня"),
        ("2027-05-29", "2027-05-29", "29 мая"),
        ("2027-05-29", None, "29 мая"),
        (None, None, "Каждую неделю"),
    ],
)
def test_dates(start, end, text):
    assert i18n.dates(trip(start, end), "ru") == text


def test_days_count_both_ends():
    assert i18n.days(trip("2027-04-01", "2027-04-13"), "en") == "13\u00a0days"


@pytest.mark.parametrize("raw", ["094 80 76 15", "+374 94 807615", "0037494807615", "94807615"])
def test_armenian_phone(raw):
    assert i18n.digits(raw) == "37494807615"


def test_locales_have_the_same_keys():
    def keys(value, path=""):
        if not isinstance(value, dict):
            return {path}
        return set().union(*(keys(item, f"{path}.{key}") for key, item in value.items()))

    assert keys(i18n.texts("hy")) == keys(i18n.texts("ru")) == keys(i18n.texts("en"))

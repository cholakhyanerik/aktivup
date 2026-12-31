"""Рисунок вершин на странице походов: горы встают по датам, и высоты у них настоящие."""

BOTTOM, TOP = 480, 170  # подножие и самая высокая вершина, остальные относительно неё
LOWEST = 60  # ниже этого горы не видно за холмом на переднем плане
SCALE = 0.9  # пикселей экрана на единицу рисунка, мельче не показываем
STEP = 200  # не меньше стольких единиц на гору, иначе подписи налезут друг на друга

# Три горы: цвет склона и тени, затем гребень, тень и снег. Точки от вершины: вправо и вниз, в долях высоты
SHAPES = (
    (
        "#616c57",
        "#2b3125",
        [
            (-0.57, 1),
            (-0.37, 0.63),
            (-0.17, 0.29),
            (-0.04, 0.02),
            (0, 0),
            (0.05, 0.02),
            (0.2, 0.31),
            (0.39, 0.65),
        ]
        + [(0.59, 1)],
        [(0.03, 1), (0.07, 0.7), (0.02, 0.47), (0.05, 0.23)],
        [(-0.14, 0.22), (-0.12, 0.27), (-0.05, 0.2), (-0.01, 0.28), (0.05, 0.19), (0.09, 0.25), (0.14, 0.2)],
    ),
    (
        "#525c49",
        "#262b21",
        [
            (-0.57, 1),
            (-0.38, 0.59),
            (-0.23, 0.29),
            (-0.14, 0.2),
            (-0.09, 0.08),
            (-0.04, 0.09),
            (0, 0),
            (0.06, 0.08),
        ]
        + [(0.12, 0.05), (0.19, 0.19), (0.3, 0.24), (0.46, 0.54), (0.66, 1)],
        [(0.03, 1), (0.08, 0.66), (-0.01, 0.37)],
        [(-0.13, 0.17), (-0.06, 0.25), (0.01, 0.16), (0.07, 0.23), (0.12, 0.16), (0.19, 0.19)],
    ),
    (
        "#77836a",
        "#384032",
        [
            (-0.47, 1),
            (-0.32, 0.66),
            (-0.18, 0.33),
            (-0.06, 0.06),
            (0, 0),
            (0.05, 0.05),
            (0.16, 0.3),
            (0.31, 0.58),
        ]
        + [(0.5, 1)],
        [(0.04, 1), (0.08, 0.7), (0.01, 0.4), (0.03, 0.18)],
        [(-0.16, 0.29), (-0.09, 0.26), (-0.03, 0.32), (0.02, 0.23), (0.07, 0.29), (0.14, 0.25)],
    ),
)


def shown(trips: list[dict]) -> list[dict]:
    """Походы, которые клуб отметил для рисунка. Без даты и высоты горе негде стоять."""
    return [trip for trip in trips if trip["peak"] and trip["date_from"] and trip["height"]]


def draw(trips: list[dict]) -> dict:
    """Пути для <svg>, места подписей в процентах. Флажки и подписи по датам, у горы свой номер среди них."""
    width = max(1200, STEP * len(trips))
    tallest = max(trip["height"] for trip in trips)
    mountains, ridges, flags, labels = [], [], [], []
    for number, trip in enumerate(trips):
        x = width * (number + 0.5) / len(trips)
        size = max(LOWEST, (BOTTOM - TOP) * trip["height"] / tallest)
        y = BOTTOM - size
        fill, dark, ridge, shade, snow = SHAPES[number % len(SHAPES)]
        ridge, shade, snow = (
            [(x + a * size, y + b * size) for a, b in part] for part in (ridge, shade, snow)
        )
        top = ridge.index((x, y))
        cap = [point for point in ridge if point[1] < snow[0][1] and snow[0][0] < point[0] < snow[-1][0]]
        parts = (fill, path(ridge)), (dark, path(ridge[top:] + shade)), ("#fff", path(cap + snow[::-1]))
        mountains.append((size, {"number": number + 1, "parts": parts}))
        ridges.append(ridge)
        flags.append(f"M{x - 6:.0f} {y - 20:.0f}h12v16h-12z")
        labels.append((round(100 * x / width, 2), round(100 * (y - 24) / BOTTOM, 2)))
    mountains.sort(key=lambda item: -item[0])  # низкие горы впереди, иначе их не видно
    return {
        "width": width,
        "mountains": [mountain for _, mountain in mountains],
        "skyline": "M" + " ".join(f"{x:.0f} {y:.0f}" for x, y in skyline(ridges)),
        "flags": flags,
        "labels": labels,
        "min_width": round(width * SCALE),
    }


def path(points: list[tuple]) -> str:
    return "M" + " ".join(f"{x:.0f} {y:.0f}" for x, y in points) + "Z"


def height_at(ridge: list[tuple], x: float) -> float:
    for (x1, y1), (x2, y2) in zip(ridge, ridge[1:], strict=False):
        if x1 <= x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return BOTTOM


def skyline(ridges: list[list[tuple]]) -> list[tuple]:
    """Верхний край всех гор вместе. Там, где одна гора сменяет другую, нужна точка их пересечения."""
    stops, line = sorted({x for ridge in ridges for x, _ in ridge}), []
    for left, right in zip(stops, stops[1:], strict=False):
        a, b = ([height_at(ridge, x) for ridge in ridges] for x in (left, right))
        line.append((left, min(a)))
        i, j = a.index(min(a)), b.index(min(b))
        if (gap := (a[j] - a[i]) + (b[i] - b[j])) > 0:
            part = (a[j] - a[i]) / gap
            line.append((left + (right - left) * part, a[i] + (b[i] - a[i]) * part))
    return [*line, (stops[-1], BOTTOM)]

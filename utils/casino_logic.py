from typing import Dict, List, Tuple

GAMES_INFO = {
    "🎲": {
        "name": "Кости / Кубики",
        "description": "Классический бросок шестигранного кубика",
        "outcomes": {
            "Четное": {"mult": 1.9, "desc": "Выпадет 2, 4 или 6"},
            "Нечетное": {"mult": 1.9, "desc": "Выпадет 1, 3 или 5"},
            "Больше 3": {"mult": 1.9, "desc": "Выпадет 4, 5 или 6"},
            "Меньше 4": {"mult": 1.9, "desc": "Выпадет 1, 2 или 3"},
            "Число 1": {"mult": 5.0, "desc": "Выпадет ровно 1"},
            "Число 2": {"mult": 5.0, "desc": "Выпадет ровно 2"},
            "Число 3": {"mult": 5.0, "desc": "Выпадет ровно 3"},
            "Число 4": {"mult": 5.0, "desc": "Выпадет ровно 4"},
            "Число 5": {"mult": 5.0, "desc": "Выпадет ровно 5"},
            "Число 6": {"mult": 5.0, "desc": "Выпадет ровно 6"},
        },
    },
    "🎯": {
        "name": "Дартс",
        "description": "Точность броска в мишень дартса",
        "outcomes": {
            "Яблочко": {"mult": 5.0, "desc": "Точный центр мишени"},
            "Красное": {"mult": 1.9, "desc": "Попадание в красный сектор"},
            "Белое": {"mult": 1.9, "desc": "Попадание в белый сектор"},
            "Мимо": {"mult": 3.0, "desc": "Бросок мимо мишени"},
        },
    },
    "🎰": {
        "name": "Слот-машина",
        "description": "Однорукий бандит с барабанами",
        "outcomes": {
            "Три семерки (777)": {"mult": 15.0, "desc": "Джекпот 777!"},
            "Любые 3 в ряд": {"mult": 5.0, "desc": "Три одинаковых символа"},
            "2 подряд одинаковых": {"mult": 1.9, "desc": "Два одинаковых символа подряд"},
        },
    },
    "🏀": {
        "name": "Баскетбол",
        "description": "Бросок мяча в корзину",
        "outcomes": {
            "Попал": {"mult": 1.8, "desc": "Точный бросок в кольцо"},
            "Не попал": {"mult": 1.8, "desc": "Мяч пролетел мимо"},
            "Застрянет": {"mult": 5.0, "desc": "Мяч застрял в дужке кольца"},
        },
    },
    "⚽": {
        "name": "Футбол",
        "description": "Пенальти по воротам",
        "outcomes": {
            "Попал": {"mult": 1.5, "desc": "Гол в ворота!"},
            "Не попал": {"mult": 2.5, "desc": "Мяч мимо ворот"},
            "От штанги": {"mult": 2.5, "desc": "Удар в штангу"},
            "Девятка": {"mult": 2.5, "desc": "Гол прямо в девятку!"},
        },
    },
    "🎳": {
        "name": "Боулинг",
        "description": "Бросок шара по кеглям",
        "outcomes": {
            "Страйк": {"mult": 4.0, "desc": "Сбиты все кегли!"},
            "Сбито 5 кеглей": {"mult": 3.0, "desc": "Сбито 5 кеглей"},
            "Сбито 4 кегли": {"mult": 3.0, "desc": "Сбито 4 кегли"},
            "Сбито 3 кегли": {"mult": 3.0, "desc": "Сбито 3 кегли"},
            "Сбито 1 кегля": {"mult": 3.0, "desc": "Сбита 1 кегля"},
            "Не попал": {"mult": 3.0, "desc": "Шар ушел в желоб"},
        },
    },
}


def check_win(emoji: str, outcome: str, value: int) -> Tuple[bool, float]:
    game_data = GAMES_INFO.get(emoji)
    if not game_data or outcome not in game_data["outcomes"]:
        return (False, 0.0)

    mult = game_data["outcomes"][outcome]["mult"]

    if emoji == "🎲":
        if outcome == "Четное":
            return (value % 2 == 0, mult)
        if outcome == "Нечетное":
            return (value % 2 != 0, mult)
        if outcome == "Больше 3":
            return (value > 3, mult)
        if outcome == "Меньше 4":
            return (value < 4, mult)
        if outcome.startswith("Число "):
            target = int(outcome.split()[-1])
            return (value == target, mult)

    elif emoji == "🎯":
        if outcome == "Яблочко":
            return (value == 6, mult)
        if outcome == "Мимо":
            return (value == 1, mult)
        if outcome == "Красное":
            return (value in {2, 4}, mult)
        if outcome == "Белое":
            return (value in {3, 5}, mult)

    elif emoji == "🎰":
        if outcome == "Три семерки (777)":
            return (value == 64, mult)

        v = value - 1
        r1 = v % 4
        r2 = (v // 4) % 4
        r3 = (v // 16) % 4

        if outcome == "Любые 3 в ряд":
            return (r1 == r2 == r3, mult)
        if outcome == "2 подряд одинаковых":
            return ((r1 == r2) or (r2 == r3), mult)

    elif emoji == "🏀":
        if outcome == "Попал":
            return (value in {4, 5}, mult)
        if outcome == "Не попал":
            return (value in {1, 2}, mult)
        if outcome == "Застрянет":
            return (value == 3, mult)

    elif emoji == "⚽":
        if outcome == "Попал":
            return (value in {3, 4, 5}, mult)
        if outcome == "Не попал":
            return (value == 1, mult)
        if outcome == "От штанги":
            return (value == 2, mult)
        if outcome == "Девятка":
            return (value == 4, mult)

    elif emoji == "🎳":
        if outcome == "Страйк":
            return (value == 6, mult)
        if outcome == "Не попал":
            return (value == 1, mult)
        if outcome == "Сбито 1 кегля":
            return (value == 2, mult)
        if outcome == "Сбито 3 кегли":
            return (value == 3, mult)
        if outcome == "Сбито 4 кегли":
            return (value == 4, mult)
        if outcome == "Сбито 5 кеглей":
            return (value == 5, mult)

    return (False, 0.0)

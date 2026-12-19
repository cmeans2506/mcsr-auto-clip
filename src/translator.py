import json
from functools import cache


@cache
def catalog(lang):
    from config import config

    with (config.translation_dir / f"{lang}.json").open(encoding="utf8") as f:
        return json.load(f)


def translate(context, text):
    from config import config

    return catalog(config.lang).get(context, {}).get(text.strip(), text)


def tr(text):
    return translate("Desktop", text)

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import edge_tts

PROJECT_ROOT = Path(__file__).resolve().parents[2]
VOICE_CATALOG_PATH = PROJECT_ROOT / "backend" / "app" / "data" / "edge_voice_catalog.json"
DEFAULT_EDGE_VOICE_ID = "en-US-AriaNeural"
UNKNOWN_GENDER_LABEL = "未知声线"

LANGUAGE_LABELS = {
    "af": "阿非利卡语",
    "am": "阿姆哈拉语",
    "ar": "阿拉伯语",
    "az": "阿塞拜疆语",
    "bg": "保加利亚语",
    "bn": "孟加拉语",
    "bs": "波斯尼亚语",
    "ca": "加泰罗尼亚语",
    "cs": "捷克语",
    "cy": "威尔士语",
    "da": "丹麦语",
    "de": "德语",
    "el": "希腊语",
    "en": "英语",
    "es": "西班牙语",
    "et": "爱沙尼亚语",
    "fa": "波斯语",
    "fi": "芬兰语",
    "fil": "菲律宾语",
    "fr": "法语",
    "ga": "爱尔兰语",
    "gl": "加利西亚语",
    "gu": "古吉拉特语",
    "he": "希伯来语",
    "hi": "印地语",
    "hr": "克罗地亚语",
    "hu": "匈牙利语",
    "id": "印尼语",
    "is": "冰岛语",
    "it": "意大利语",
    "iu": "因纽特语",
    "ja": "日语",
    "jv": "爪哇语",
    "ka": "格鲁吉亚语",
    "kk": "哈萨克语",
    "km": "高棉语",
    "kn": "卡纳达语",
    "ko": "韩语",
    "lo": "老挝语",
    "lt": "立陶宛语",
    "lv": "拉脱维亚语",
    "mk": "马其顿语",
    "ml": "马拉雅拉姆语",
    "mn": "蒙古语",
    "mr": "马拉地语",
    "ms": "马来语",
    "mt": "马耳他语",
    "my": "缅甸语",
    "nb": "挪威语",
    "ne": "尼泊尔语",
    "nl": "荷兰语",
    "pl": "波兰语",
    "ps": "普什图语",
    "pt": "葡萄牙语",
    "ro": "罗马尼亚语",
    "ru": "俄语",
    "si": "僧伽罗语",
    "sk": "斯洛伐克语",
    "sl": "斯洛文尼亚语",
    "so": "索马里语",
    "sq": "阿尔巴尼亚语",
    "sr": "塞尔维亚语",
    "su": "巽他语",
    "sv": "瑞典语",
    "sw": "斯瓦希里语",
    "ta": "泰米尔语",
    "te": "泰卢固语",
    "th": "泰语",
    "tr": "土耳其语",
    "uk": "乌克兰语",
    "ur": "乌尔都语",
    "uz": "乌兹别克语",
    "vi": "越南语",
    "zh": "中文",
    "zu": "祖鲁语",
}

REGION_LABELS = {
    "AE": "阿联酋",
    "AF": "阿富汗",
    "AL": "阿尔巴尼亚",
    "AR": "阿根廷",
    "AT": "奥地利",
    "AU": "澳大利亚",
    "AZ": "阿塞拜疆",
    "BA": "波斯尼亚和黑塞哥维那",
    "BD": "孟加拉国",
    "BE": "比利时",
    "BG": "保加利亚",
    "BH": "巴林",
    "BO": "玻利维亚",
    "BR": "巴西",
    "CA": "加拿大",
    "CH": "瑞士",
    "CL": "智利",
    "CN": "中国大陆",
    "CO": "哥伦比亚",
    "CR": "哥斯达黎加",
    "CU": "古巴",
    "CZ": "捷克",
    "DE": "德国",
    "DK": "丹麦",
    "DO": "多米尼加",
    "DZ": "阿尔及利亚",
    "EC": "厄瓜多尔",
    "EE": "爱沙尼亚",
    "EG": "埃及",
    "ES": "西班牙",
    "ET": "埃塞俄比亚",
    "FI": "芬兰",
    "FR": "法国",
    "GB": "英国",
    "GE": "格鲁吉亚",
    "GQ": "赤道几内亚",
    "GR": "希腊",
    "GT": "危地马拉",
    "HK": "中国香港",
    "HN": "洪都拉斯",
    "HR": "克罗地亚",
    "HU": "匈牙利",
    "ID": "印度尼西亚",
    "IE": "爱尔兰",
    "IL": "以色列",
    "IN": "印度",
    "IQ": "伊拉克",
    "IR": "伊朗",
    "IS": "冰岛",
    "IT": "意大利",
    "JO": "约旦",
    "JP": "日本",
    "KE": "肯尼亚",
    "KH": "柬埔寨",
    "KR": "韩国",
    "KW": "科威特",
    "KZ": "哈萨克斯坦",
    "LA": "老挝",
    "LB": "黎巴嫩",
    "LK": "斯里兰卡",
    "LT": "立陶宛",
    "LV": "拉脱维亚",
    "LY": "利比亚",
    "MA": "摩洛哥",
    "MK": "北马其顿",
    "MM": "缅甸",
    "MN": "蒙古",
    "MT": "马耳他",
    "MX": "墨西哥",
    "MY": "马来西亚",
    "NG": "尼日利亚",
    "NI": "尼加拉瓜",
    "NL": "荷兰",
    "NO": "挪威",
    "NP": "尼泊尔",
    "NZ": "新西兰",
    "OM": "阿曼",
    "PA": "巴拿马",
    "PE": "秘鲁",
    "PH": "菲律宾",
    "PK": "巴基斯坦",
    "PL": "波兰",
    "PR": "波多黎各",
    "PT": "葡萄牙",
    "PY": "巴拉圭",
    "QA": "卡塔尔",
    "RO": "罗马尼亚",
    "RS": "塞尔维亚",
    "RU": "俄罗斯",
    "SA": "沙特阿拉伯",
    "SE": "瑞典",
    "SG": "新加坡",
    "SI": "斯洛文尼亚",
    "SK": "斯洛伐克",
    "SO": "索马里",
    "SV": "萨尔瓦多",
    "SY": "叙利亚",
    "TN": "突尼斯",
    "TR": "土耳其",
    "TW": "中国台湾",
    "TZ": "坦桑尼亚",
    "UA": "乌克兰",
    "US": "美国",
    "UY": "乌拉圭",
    "UZ": "乌兹别克斯坦",
    "VE": "委内瑞拉",
    "VN": "越南",
    "YE": "也门",
    "ZA": "南非",
}

SPECIAL_VARIANT_LABELS = {
    "zh-CN": "中国大陆（普通话）",
    "zh-CN-liaoning": "中国辽宁（东北官话）",
    "zh-CN-shaanxi": "中国陕西（中原官话）",
    "zh-HK": "中国香港（粤语）",
    "zh-TW": "中国台湾（国语）",
    "iu-Cans-CA": "加拿大（加拿大原住民音节）",
    "iu-Latn-CA": "加拿大（拉丁转写）",
}

GENDER_LABELS = {
    "Female": "女声",
    "Male": "男声",
}

CONTENT_CATEGORY_LABELS = {
    "Cartoon": "动画",
    "Conversation": "对话",
    "Copilot": "助手",
    "Dialect": "方言",
    "General": "通用",
    "News": "新闻",
    "Novel": "小说",
    "Sports": "体育",
}

PERSONALITY_LABELS = {
    "Approachable": "亲和",
    "Authentic": "真实",
    "Authority": "权威",
    "Bright": "明亮",
    "Caring": "关怀",
    "Calm": "平静",
    "Casual": "自然",
    "Cheerful": "愉悦",
    "Clear": "清晰",
    "Comfort": "舒缓",
    "Confident": "自信",
    "Considerate": "体贴",
    "Conversational": "谈话感",
    "Cute": "可爱",
    "Expressive": "表现力",
    "Friendly": "友好",
    "Honest": "真诚",
    "Humorous": "幽默",
    "Lively": "活泼",
    "Passion": "热情",
    "Pleasant": "悦耳",
    "Positive": "积极",
    "Professional": "专业",
    "Rational": "理性",
    "Reliable": "可靠",
    "Reserved": "沉稳",
    "Serious": "严肃",
    "Sincere": "真挚",
    "Sunshine": "阳光",
    "Warm": "温暖",
}

CHINESE_VOICE_NAME_LABELS = {
    "HsiaoChen": "晓臻",
    "HsiaoYu": "晓雨",
    "HiuGaai": "晓佳",
    "HiuMaan": "晓曼",
    "WanLung": "云龙",
    "Xiaobei": "晓北",
    "Xiaochen": "晓辰",
    "Xiaohan": "晓涵",
    "Xiaomeng": "晓梦",
    "Xiaomo": "晓墨",
    "Xiaoni": "晓妮",
    "Xiaoqiu": "晓秋",
    "Xiaorou": "晓柔",
    "Xiaorui": "晓睿",
    "Xiaoshuang": "晓双",
    "Xiaoxiao": "晓晓",
    "Xiaoxuan": "晓萱",
    "Xiaoyan": "晓颜",
    "Xiaoyi": "晓伊",
    "Xiaoyou": "晓悠",
    "Xiaozhen": "晓甄",
    "Yunfeng": "云枫",
    "Yunhao": "云皓",
    "Yunjian": "云健",
    "YunJhe": "云哲",
    "Yunxia": "云夏",
    "Yunxi": "云希",
    "Yunyang": "云扬",
    "Yunye": "云野",
    "Yunze": "云泽",
}


def build_voice_catalog(voices: list[dict[str, Any]]) -> dict[str, object]:
    """将Edge-TTS语音列表转换为项目运行时语音目录。

    参数:
        voices: edge_tts.list_voices返回的原始语音字典列表。

    返回:
        可序列化为JSON的语音目录对象。

    可能抛出:
        ValueError: 当Edge-TTS返回空语音列表时抛出。
    """
    if not voices:
        raise ValueError("Edge-TTS没有返回可用语音")

    categories: defaultdict[str, dict[str, str]] = defaultdict(dict)
    default_category = ""
    default_voice = ""

    for voice in sorted(voices, key=get_voice_sort_key):
        category, label, voice_id = build_voice_entry(voice=voice)
        categories[category][label] = voice_id

        if voice_id == DEFAULT_EDGE_VOICE_ID:
            default_category = category
            default_voice = label

    normalized_categories = dict(categories)
    if not default_category or not default_voice:
        default_category = next(iter(normalized_categories))
        default_voice = next(iter(normalized_categories[default_category]))

    return {
        "default_category": default_category,
        "default_voice": default_voice,
        "categories": normalized_categories,
    }


def build_voice_entry(voice: dict[str, Any]) -> tuple[str, str, str]:
    """把单个Edge-TTS语音转换为分类名、展示名和语音ID。

    参数:
        voice: Edge-TTS返回的单个语音字典。

    返回:
        分类名、前端展示名、Edge-TTS ShortName。

    可能抛出:
        KeyError: 当Edge-TTS返回数据缺少必要字段时抛出。
    """
    voice_id = str(voice["ShortName"])
    locale = str(voice["Locale"])
    language_label = build_language_label(locale=locale)
    variant_label = build_variant_label(locale=locale)
    voice_name = build_voice_display_name(voice_id=voice_id, locale=locale)
    gender_label = GENDER_LABELS.get(str(voice.get("Gender", "")), UNKNOWN_GENDER_LABEL)
    voice_tags = build_voice_tag_label(voice=voice)
    category = f"{language_label} · {variant_label} · {locale}"
    label_parts = [voice_name, gender_label]

    if voice_tags:
        label_parts.append(voice_tags)

    label_parts.append(voice_id)
    label = " · ".join(label_parts)

    return category, label, voice_id


def build_language_label(locale: str) -> str:
    """根据locale生成中文语言标签。

    参数:
        locale: Edge-TTS语音的locale，例如zh-CN或en-US。

    返回:
        中文语言名称；未知语言回退到原始语言代码。

    可能抛出:
        正常字典查询不会主动抛出异常。
    """
    language_code = locale.split("-", maxsplit=1)[0]

    return LANGUAGE_LABELS.get(language_code, language_code)


def build_variant_label(locale: str) -> str:
    """根据locale生成中文地区和方言标签。

    参数:
        locale: Edge-TTS语音的locale，例如zh-CN-liaoning。

    返回:
        中文地区/方言标签；未知地区回退到region代码。

    可能抛出:
        正常字符串处理不会主动抛出异常。
    """
    if locale in SPECIAL_VARIANT_LABELS:
        return SPECIAL_VARIANT_LABELS[locale]

    locale_parts = locale.split("-")
    region_code = locale_parts[-1]
    region_label = REGION_LABELS.get(region_code, region_code)
    script_label = build_script_label(locale_parts=locale_parts)

    if script_label:
        return f"{region_label}（{script_label}）"

    return region_label


def build_script_label(locale_parts: list[str]) -> str:
    """从locale片段中提取脚本或变体说明。

    参数:
        locale_parts: 按短横线拆分后的locale片段。

    返回:
        脚本/变体中文说明；没有脚本时返回空字符串。

    可能抛出:
        正常列表读取不会主动抛出异常。
    """
    if len(locale_parts) < 3:
        return ""

    script_code = locale_parts[1]
    script_labels = {
        "Cans": "加拿大原住民音节",
        "Latn": "拉丁转写",
    }

    return script_labels.get(script_code, script_code)


def build_voice_display_name(voice_id: str, locale: str) -> str:
    """从Edge-TTS ShortName生成更短的人类可读音色名。

    参数:
        voice_id: Edge-TTS ShortName，例如zh-CN-XiaoxiaoNeural。
        locale: Edge-TTS locale，用于剥离前缀。

    返回:
        中文或英文音色名。

    可能抛出:
        正常字符串处理不会主动抛出异常。
    """
    raw_name = voice_id.removeprefix(f"{locale}-").removesuffix("Neural")

    return CHINESE_VOICE_NAME_LABELS.get(raw_name, raw_name)


def build_voice_tag_label(voice: dict[str, Any]) -> str:
    """把Edge-TTS VoiceTag转换成中文标签串。

    参数:
        voice: Edge-TTS返回的单个语音字典。

    返回:
        中文标签串，例如新闻/小说 · 温暖；没有标签时返回空字符串。

    可能抛出:
        正常字典读取不会主动抛出异常。
    """
    raw_voice_tag = voice.get("VoiceTag")
    if not isinstance(raw_voice_tag, dict):
        return ""

    content_labels = translate_tag_values(
        raw_voice_tag.get("ContentCategories"),
        CONTENT_CATEGORY_LABELS,
    )
    personality_labels = translate_tag_values(
        raw_voice_tag.get("VoicePersonalities"),
        PERSONALITY_LABELS,
    )
    label_groups = ["/".join(labels) for labels in [content_labels, personality_labels] if labels]

    return " · ".join(label_groups)


def translate_tag_values(raw_values: object, label_map: dict[str, str]) -> list[str]:
    """把Edge-TTS英文标签列表转换为中文标签列表。

    参数:
        raw_values: Edge-TTS返回的标签列表。
        label_map: 英文标签到中文标签的映射。

    返回:
        翻译后的标签列表；无法识别的标签保留原文。

    可能抛出:
        正常类型判断不会主动抛出异常。
    """
    if not isinstance(raw_values, list):
        return []

    translated_values = []
    for value in raw_values:
        normalized_value = str(value).strip()
        translated_values.append(label_map.get(normalized_value, normalized_value))

    return translated_values


def get_voice_sort_key(voice: dict[str, Any]) -> tuple[str, str]:
    """生成稳定排序键，保证刷新后的JSON diff可读。

    参数:
        voice: Edge-TTS返回的单个语音字典。

    返回:
        按Locale和ShortName排序的元组。

    可能抛出:
        正常字典读取不会主动抛出异常。
    """
    return str(voice.get("Locale", "")), str(voice.get("ShortName", ""))


def write_voice_catalog(catalog: dict[str, object], output_path: Path) -> None:
    """将语音目录写入JSON文件。

    参数:
        catalog: build_voice_catalog生成的目录对象。
        output_path: 要写入的JSON文件路径。

    返回:
        无。

    可能抛出:
        OSError: 当目标目录或文件无法写入时抛出。
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def count_catalog_voices(catalog: dict[str, object]) -> int:
    """统计目录中的语音数量。

    参数:
        catalog: build_voice_catalog生成的目录对象。

    返回:
        目录中所有分类下的语音数量。

    可能抛出:
        ValueError: 当catalog中的categories不是预期结构时抛出。
    """
    categories = catalog.get("categories")
    if not isinstance(categories, dict):
        raise ValueError("语音目录缺少categories")

    voice_count = 0
    for voices in categories.values():
        if not isinstance(voices, dict):
            raise ValueError("语音分类必须是对象")
        voice_count += len(voices)

    return voice_count


async def refresh_voice_catalog() -> None:
    """从Edge-TTS拉取最新语音列表并刷新项目JSON数据文件。

    参数:
        无。

    返回:
        无。

    可能抛出:
        ValueError: 当Edge-TTS没有返回语音时抛出。
        OSError: 当JSON文件无法写入时抛出。
    """
    voices = await edge_tts.list_voices()
    catalog = build_voice_catalog(voices=voices)
    write_voice_catalog(catalog=catalog, output_path=VOICE_CATALOG_PATH)
    voice_count = count_catalog_voices(catalog=catalog)
    print(f"Refreshed {voice_count} voices: {VOICE_CATALOG_PATH}")


def main() -> None:
    """执行语音目录刷新脚本。

    参数:
        无。

    返回:
        无。

    可能抛出:
        refresh_voice_catalog中抛出的异常会继续向外抛出，使脚本失败可见。
    """
    asyncio.run(refresh_voice_catalog())


if __name__ == "__main__":
    main()

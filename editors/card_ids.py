"""以标签页为单位分配卡片编号，复制时保留各语言文本并重新分配编号。"""

import uuid
from copy import deepcopy

_LANGUAGE_RECORD_KEY = "_language_texts"
_CARD_UID_KEY = "_card_uid"


def _all_tabs(manager):
    for pack in getattr(manager, "packs", None) or []:
        for tab in (pack.get("tabs") if isinstance(pack, dict) else None) or []:
            if isinstance(tab, dict):
                yield tab


def _new_card_uid(manager):
    in_use = {tab.get(_CARD_UID_KEY) for tab in _all_tabs(manager)}
    while True:
        uid = uuid.uuid4().hex
        if uid not in in_use:
            return uid


def _assign_card_uids(manager):
    """给没有编号的卡补上编号；同一编号出现在多张卡上时（如旧数据），后出现的改发新编号。"""
    seen = set()
    for tab in _all_tabs(manager):
        uid = tab.get(_CARD_UID_KEY)
        if not uid or uid in seen:
            uid = tab[_CARD_UID_KEY] = _new_card_uid(manager)
        seen.add(uid)


def _card_uid(manager, tab):
    uid = tab.get(_CARD_UID_KEY)
    if not uid:
        uid = tab[_CARD_UID_KEY] = _new_card_uid(manager)
    return uid


def _renew_copied_tab_uids(manager, before, source):
    """复制卡片之后：副本领新的内部编号，并带上原卡的各语言文字记录（before 是复制前所有卡片的 id）。"""
    for tab in _all_tabs(manager):
        if id(tab) not in before:
            tab[_CARD_UID_KEY] = _new_card_uid(manager)
            record = source.get(_LANGUAGE_RECORD_KEY) if isinstance(source, dict) else None
            if isinstance(record, dict):
                tab[_LANGUAGE_RECORD_KEY] = deepcopy(record)
                tab[_LANGUAGE_RECORD_KEY]["card"] = tab[_CARD_UID_KEY]


def _renew_copied_pack_uids(manager, before):
    """复制卡包之后：整个卡包是深拷贝来的，编号也被复制了，副本里的卡都发新编号。"""
    for tab in _all_tabs(manager):
        if id(tab) not in before:
            tab[_CARD_UID_KEY] = _new_card_uid(manager)
            if isinstance(tab.get(_LANGUAGE_RECORD_KEY), dict):
                tab[_LANGUAGE_RECORD_KEY]["card"] = tab[_CARD_UID_KEY]

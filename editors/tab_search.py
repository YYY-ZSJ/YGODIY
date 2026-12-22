"""把卡库搜索结果填入标签页。"""

from card_library import offline_card_data
from editors.tab_storage import _enable_text_adjust_defaults_in_data, _tab_title_from_data


def search_tab_from_card(card):
    data = offline_card_data(card)
    data.update(template=0, language=0, tc_type=0, translation=0, _search_card_id=data["cardpass"])
    _enable_text_adjust_defaults_in_data(data)
    return {"title": _tab_title_from_data(data, data["cardpass"]), "data": data}

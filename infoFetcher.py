import os
import pickle
import re
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import cloudscraper
import requests
from bs4 import BeautifulSoup
from cryptography.fernet import Fernet, InvalidToken
from opencc import OpenCC
from PIL import Image
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from requests.exceptions import RequestException

import card_library
from runtime_paths import rpath
from ygopack import cardinfo

_ARROW_DIRECTIONS = "↖↑↗←→↙↓↘"


def _section(nodes):
    """百鸽用 hr 分段，官方数据库同时有 br 和转义的换行标记。"""
    parts = []
    for node in nodes:
        if node.name == "hr":
            break
        if node.name == "br":
            parts.append("\n")
        elif node.name != "div" or "text_title" not in node.get("class", []):
            parts.append(node.get_text())
    text = re.sub(r"<br\s*/?>", "\n", "".join(parts).strip(), flags=re.I)
    return re.sub(r"(?<=。)\n|\n(?=●)", "", text)


def _type_line(details):
    name = details.find("strong")
    if name:
        return _section(name.next_siblings)
    return next((line for line in details.stripped_strings if line.startswith("[")), "")


def _result_code(row):
    # 日英卡名和 cid 也在 h3 内。只有不带语言和 cid 标记的数字才是卡片密码。
    for item in row.select("div.names h3 span:not([lang]):not(.cid)"):
        code = item.get_text(strip=True)
        if code.isascii() and code.isdigit():
            return code
    return ""


def transform_mark(s: str) -> str:
    s = s.replace('・', '·')
    s = s.replace('“', '「')
    s = s.replace('”', '」')
    return s


def _matching_card_result(soup, password):
    wanted = str(password).zfill(8)
    for row in soup.select("div.row.card.result"):
        code = _result_code(row)
        if code and code.zfill(8) == wanted:
            return row
    return None


class InfoFetcher:
    def __init__(self, offical_cn=False) -> None:
        self.session_baige = requests.Session()
        self.session_jp = requests.Session()
        self.session_en = cloudscraper.create_scraper()
        self.session_ygopro = requests.Session()
        self.session_offcial_cn = requests.Session()

        self.language = ''
        self.card_pass = ''

        self._reset_card()
        self.offical_cn = offical_cn
        self.offical_cn_card = None
        self.local_image_use = False
        self.local_image_source = ''

    def _reset_card(self):
        self.card_img = None
        self.card_type = '怪兽卡'
        self.level = 0
        self.cdb_original = None
        self.card_name = ''
        self.effect_text = ''
        self.lb_text = ''
        self.call_way = ''
        self.extra1 = ''
        self.extra2 = ''
        self.race = ''
        self.attribute = ''
        self.MT_type = '通常'
        self.link_arrow_status = [False] * len(_ARROW_DIRECTIONS)
        self.atk_num = ''
        self.def_num = ''
        self.lb_level = ''
        self.card_pack = ''
        self.valid = True

    def set_trans_type(self, value: bool):
        self.offical_cn = value

    def set_card_pass(self, card_pass: str, language: str):
        self.card_pass = card_pass
        self.language = language

        self._reset_card()
        self.card_img = Image.new('RGBA', (100, 100), color='white')

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self.update_card_img),
                executor.submit(self.update_other)]

            for future in futures:
                future.result()

    def update_card_img(self):
        # 离线卡库里有这张卡的卡图就直接用
        card_img = card_library._local_card_image(self.card_pass)
        if card_img is not None:
            self.card_img = card_img
            return
        if self.local_image_use and self.local_image_source != '':
            for name in dict.fromkeys((self.card_pass, self.card_pass.lstrip("0"))):
                for extension in (".png", ".jpg"):
                    path = os.path.join(self.local_image_source, name + extension)
                    try:
                        with Image.open(path) as source:
                            self.card_img = source.convert("RGBA")
                        return
                    except OSError:
                        continue
        self.fetch_img_online()

    def fetch_img_online(self):
        url = f"https://images.ygoprodeck.com/images/cards_cropped/{self.card_pass.lstrip('0')}.jpg"
        try:
            response = self.session_ygopro.get(url, timeout=8)
            if response.status_code == 200:
                image_data = BytesIO(response.content)
                self.card_img = Image.open(image_data).convert('RGBA')
        except (RequestException, OSError):
            pass

    def update_other(self):
        if card_library._apply_local_info(self):
            return
        try:
            page = self._page(self.session_baige, f"https://ygocdb.com/?search={self.card_pass}")
            row = _matching_card_result(page, self.card_pass)
            if row is None:
                self.valid = False
                return
            details = row.select_one("div.col-md-3.col-xs-12")
            self._read_types(_type_line(details))
            japanese = self.language in ("日文", "日文注音")
            if "中文" in self.language:
                self._read_chinese(row, details)
            elif not japanese:
                self._read_english(row)
            self._read_japanese(row, pack_only=not japanese)
        except (RequestException, AttributeError, IndexError, KeyError, ValueError, TypeError):
            self.valid = False

    @staticmethod
    def _page(session, url):
        response = session.get(url, timeout=8)
        response.raise_for_status()
        return BeautifulSoup(response.text, "html.parser")

    def _read_types(self, detail):
        tags_text, separator, values = detail.strip().partition("]")
        tags = tags_text.removeprefix("[").split("|")
        self.card_type = tags[0] + "卡"
        if not separator or self.card_type not in cardinfo.CARD_TYPES:
            raise ValueError("无法识别卡片类型")
        if self.card_type != "怪兽卡":
            self.MT_type = tags[1] if len(tags) > 1 else "通常"
            return
        typ = cardinfo.TYPE_MONSTER
        for tag in tags[1:]:
            typ |= cardinfo.CALL_WAY_BITS.get(tag, 0) | cardinfo.EXTRA_BITS.get(tag, 0)
        self.call_way, self.extra1, self.extra2 = cardinfo.monster_options(typ)
        match = re.fullmatch(
            r"\s*([^/\s]+)/(\S)\s*\[(?:[★☆]|LINK-)(\d+)]\s*([0-9]+|[?？])/([0-9]+|[?？-])\s*(.*)",
            values, flags=re.S,
        )
        if not match:
            raise ValueError("无法识别怪兽资料")
        race, self.attribute, level, self.atk_num, self.def_num, detail = match.groups()
        self.race = race + "族"
        self.level = int(level)
        if self.call_way == "连接":
            self.link_arrow_status = [arrow in detail for arrow in _ARROW_DIRECTIONS]
            if sum(self.link_arrow_status) != self.level:
                raise ValueError("连接箭头与连接值不符")
        if self.extra1 == "灵摆":
            self.lb_level = detail.split("/")[0].strip()
            if not self.lb_level.isdigit():
                raise ValueError("无法识别灵摆刻度")

    def _official_text(self):
        if self.offical_cn_card is None:
            with open(rpath("mold/secret.key"), "rb") as key_file:
                cipher = Fernet(key_file.read())
            url = "https://gitee.com/scutlzl/game-king-card-maker/raw/master/data/card_dict.pkl"
            response = self.session_offcial_cn.get(url, timeout=8)
            response.raise_for_status()
            self.offical_cn_card = pickle.loads(cipher.decrypt(response.content))
        return self.offical_cn_card.get(self.card_pass)

    def _read_chinese(self, row, details):
        name = row.select_one("div.names h2 span").text
        sections = [_section(hr.next_siblings) for hr in details.find_all("hr")]
        effect = sections[-1] if sections else ""
        pendulum = sections[0] if len(sections) > 1 else ""
        try:
            official = self._official_text() if self.offical_cn else None
        except (OSError, ValueError, InvalidToken, pickle.UnpicklingError, EOFError):
            official = None
        if official:
            name, effect, pendulum = official[:3]
        simplified = self.language == "简体中文"
        if simplified:
            name = name.replace("·", "・")
        converter = OpenCC("t2s" if simplified else "s2t")
        texts = [converter.convert(value) for value in (name, effect, pendulum)]
        if official:
            texts = [transform_mark(value) for value in texts]
        self.card_name, self.effect_text, self.lb_text = texts

    def _read_japanese(self, row, *, pack_only):
        link = row.select_one("div.btn-group a[href]")
        if not link:
            if not pack_only:
                self.valid = False
            return
        try:
            page = self._page(self.session_jp, link["href"])
        except RequestException:
            if not pack_only:
                self.valid = False
            return
        pack = page.select_one("div.card_number")
        self.card_pack = pack.get_text(strip=True) if pack else ""
        if pack_only:
            return
        self._read_official_page(page)

    def _read_english(self, row):
        links = row.select("ul.dropdown-menu.btn-db-dropdown-menu li a")
        url = next((a.get("href") for a in links if a.get_text(strip=True) == "英文"), None)
        if not url:
            self.valid = False
            return
        self._read_official_page(self._page(self.session_en, url))

    def _read_official_page(self, page):
        heading = page.select_one(".cardname h1, #cardname h1")
        # 日文标题前还有一行假名注音。
        self.card_name = list(heading.stripped_strings)[-1]
        boxes = page.select("div.item_box_text")
        if self.extra1 == "灵摆":
            self.lb_text = _section(boxes[0].children)
            boxes = boxes[1:]
        self.effect_text = _section(boxes[0].children)


class CardNameFetcher:
    def __init__(self, page_size=5, img_height=90) -> None:
        self.session = requests.Session()
        self.session_img = requests.Session()
        self.page_size = page_size
        self.img_height = img_height
        self.serach_text = ''

        self.total_len = 0
        self.info_len = 0
        self.current_page = 1
        self.card_img_list = [QPixmap() for _ in range(self.page_size)]
        self.name_list = ['' for _ in range(self.page_size)]
        self.code_list = ['' for _ in range(self.page_size)]
        self.detail_list = ['' for _ in range(self.page_size)]
        pass

    def search_info(self, search_text='', current_page=1):
        # 离线卡库可用时在本地搜索（含高级搜索条件 self._advanced_filters），否则联网
        if card_library._search_local_cards(self, search_text, current_page):
            return
        self.serach_text = search_text
        self.current_page = current_page
        self.total_len = 0
        self.info_len = 0
        for i in range(self.page_size):
            self.card_img_list[i] = QPixmap()
            self.name_list[i] = ''
            self.code_list[i] = ''
            self.detail_list[i] = ''
        self.fetch_info()

    def fetch_info(self):
        url = f'https://ygocdb.com/?search={self.serach_text}'
        try:
            response = self.session.get(url, timeout=8)
            if response.status_code != 200:
                return

            soup = BeautifulSoup(response.text, 'html.parser')
            div_container = soup.find('main').find('div', class_='container')
            total_list = div_container.find_all('div', class_='row card result')
            self.total_len = len(total_list)
            res_list = total_list[(self.current_page - 1) * self.page_size:self.current_page * self.page_size]
            self.info_len = len(res_list)

            for i, res in enumerate(res_list):
                left_div = res.find('div', class_='col-md-3 col-xs-4')
                img_url = left_div.find('img').get('src')
                resp = self.session_img.get(img_url, timeout=8)
                if resp.status_code == 200:
                    img_data = resp.content
                    pixmap = QPixmap()
                    pixmap.loadFromData(img_data)
                    self.card_img_list[i] = pixmap.scaledToHeight(self.img_height, Qt.SmoothTransformation)
                else:
                    pix = QPixmap(62, 90)
                    pix.fill(Qt.white)
                    self.card_img_list[i] = pix

                mid_div = res.find('div', class_='col-md-6 col-xs-8 names')
                card_name = ''
                card_name_h2 = mid_div.find('h2')
                if card_name_h2:
                    card_name = card_name_h2.find('span').text

                card_code = _result_code(res)
                details = res.select_one("div.col-md-3.col-xs-12")
                detail = " ".join(_type_line(details).split()) if details else ""
                self.name_list[i] = card_name
                self.code_list[i] = card_code
                self.detail_list[i] = detail
        except (RequestException, AttributeError, IndexError, ValueError):
            self.info_len = 0


class RDFetcher:
    def __init__(self) -> None:
        self.session_ygopro = requests.Session()
        self.card_pass = ''
        self.card_info_dict = None
        self.valid = True

    def set_card_pass(self, card_pass: str):
        self.card_img = None
        self.card_info = None
        self.card_pass = card_pass
        self.card_img = Image.new('RGBA', (100, 100), color='white')

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self.fetch_img_online),
                executor.submit(self.fetch_text_info)]

            for future in futures:
                future.result()
        pass

    def fetch_img_online(self):
        url = f"https://images.ygoprodeck.com/images/cards_cropped/{self.card_pass.lstrip('0')}.jpg"
        try:
            response = self.session_ygopro.get(url, timeout=8)
            if response.status_code == 200:
                image_data = BytesIO(response.content)
                self.card_img = Image.open(image_data).convert('RGBA')
        except RequestException:
            pass

    def fetch_text_info(self):
        self.load_rd_info()
        if self.card_info_dict is not None:
            if self.card_pass in self.card_info_dict:
                self.valid = True
                self.card_info = self.card_info_dict[self.card_pass]
            else:
                self.valid = False
                pass
        pass

    def load_rd_info(self):
        if self.card_info_dict is None:
            url = 'https://gitee.com/scutlzl/game-king-card-maker/raw/master/data/csjd_info.pkl'
            with open(rpath('mold/secret.key'), 'rb') as key_file:
                key = key_file.read()
            cipher = Fernet(key)
            try:
                response = requests.get(url, timeout=8)
                encrypted_data = response.content
                decrypted_data = cipher.decrypt(encrypted_data)
                self.card_info_dict = pickle.loads(decrypted_data)
            except:
                pass
        pass

    pass

if __name__ == '__main__':

    pass

# -*- coding: utf-8 -*-
"""Извлечение каталога Polyroll (Aquatherm / Heliroma) -> polyroll.jsonl + polyroll_tables.json
Запуск:  python -I -X utf8 E:/.IDEAS/pipe-calc/db/extract_polyroll.py
Скрипт падает (и ничего не пишет), если число строк, столбцов или заголовок не сошлись с ожиданием.
Столбцы в SPEC идут СПРАВА НАЛЕВО, как читается таблица, после מק"ט חוליות; сверены с картинками страниц.
"""
import json, re, sys
from collections import Counter
from pathlib import Path
import pymupdf

DB = Path(__file__).resolve().parent
PDF = DB.parent.parent / "plason_pdfs" / "Polyroll-Heliroma_HE_020325_4web-1.pdf"
AQ, HE, HU = "Huliot-Aquatherm", "Huliot-Heliroma", "Huliot"
SKU = re.compile(r"^\*?(\d{8,10})\*?$")
HEB = re.compile(r"[\u0590-\u05ff]")

# Столбцы: alt=короткий/заводской код, size=размер, @X=резьба, kg/bag/carton, kgm=кг на метр, len, sdr, прочее -> dims
# Режим d: one | two (d1xd2) | tee (d1=d2=d3) | tee3 (d1xd2xd3) | teeth (резьбовой тройник) | none
SPEC = []
def T(page, n, he, ru, typ, system, cols, d="one", **kw):
    SPEC.append(dict(page=page, n=n, he=he, ru=ru, type=typ, system=system, cols=cols, d=d, **kw))
S = "socket"
# --- Aquatherm, вода, 18-34
PIPE = "alt size sdr d S d1 kgm l_per_m"
T(18, 5, "צינורות PPR למים חמים וקרים - צינור פולירול PN20 / SDR6", "Труба PPR SDR6 PN20 (без стекловолокна)", "pipe", "none", PIPE, pn=20)
T(18, 10, "צינורות PPR פייזר (מחוזק בסיבי זכוכית) למים חמים וקרים - צינור פולירול PN16 / SDR7.4", "Труба PPR Faser SDR7.4 PN16", "pipe", "none", PIPE, pn=16)
T(19, 10, "ברך לריתוך 45° פנים/פנים", "Отвод 45° раструб/раструб", "elbow45", S, "alt size d z I D", angle=45)
T(19, 10, "ברך לריתוך 90° פנים/פנים", "Отвод 90° раструб/раструб", "elbow90", S, "alt size d z I D", angle=90)
T(20, 4, "ברך לריתוך פולירול 45° פנים/חוץ", "Отвод 45° раструб/хвостовик", "elbow45", S, "alt size z z1 I I1 D", angle=45)
T(20, 4, "ברך לריתוך פולירול 90° פנים/חוץ", "Отвод 90° раструб/хвостовик", "elbow90", S, "alt size z z1 I I1 D", angle=90)
T(20, 10, "מסעף לריתוך", "Тройник равный", "tee", S, "alt size d z I D", "tee")
T(21, 36, "מסעף מצרה לריתוך", "Тройник переходной", "tee_reducing", S, "alt size d l z D d1 l1 z1 D1 d2 l2 z2", "tee3")
T(22, 10, "פקק סופי", "Заглушка", "cap", S, "alt size d l z D")
T(22, 3, "קטע מעבר (אומגה)", "Обвод (омега)", "other", S, "alt size s h l")
T(22, 10, "מצמד לריתוך פולירול", "Муфта", "coupling", S, "alt size d l z D")
T(23, 30, "מצמד מצרה לריתוך - פנים/חוץ", "Переход (муфта переходная) раструб/хвостовик", "reducer", S, "alt size d d1 l z D", "two")
T(24, 26, "רוכב לריתוך", "Седло вварное", "saddle", S, "alt size d d1 d2 l z D", "two")
T(25, 4, "ברך לריתוך הברגה לנקודת מים עם משטח ריסון - תבריג פנימי", "Угол-водорозетка с крепёжной планкой, ВР", "elbow_thread", S, "alt size d l z D l1 z1 D1 L c @R", tk="female", angle=90)
T(25, 5, "ברך לריתוך הברגה לנקודת מים - תבריג חיצוני", "Угол с наружной резьбой", "elbow_thread", S, "alt size d L z D Z1 D1 @R", tk="male", angle=90)
T(25, 6, "ברך לריתוך הברגה לנקודת מים - תבריג פנימי", "Угол с внутренней резьбой", "elbow_thread", S, "alt size d L z D L1 Z1 D1 @R", tk="female", angle=90)
T(26, 9, "מסעף לריתוך הברגה - תבריג פנימי", "Тройник с внутренней резьбой", "tee_thread", S, "alt size d L z D L1 Z1 D1 @R", "teeth", tk="female")
T(26, 1, "מסעף לריתוך הברגה - תבריג חיצוני", "Тройник с наружной резьбой", "tee_thread", S, "alt size d l z z2 D l1 D1 @R", "teeth", tk="male")
T(27, 5, "מתאם לריתוך הברגה עגול - תבריג פנימי", "Адаптер круглый, внутренняя резьба", "adapter_thread", S, "alt size d l z D L @R", tk="female")
T(27, 5, "מתאם לריתוך הברגה עגול - תבריג חיצוני", "Адаптер круглый, наружная резьба", "adapter_thread", S, "alt size d L z D @R", tk="male")
T(28, 8, "מתאם לריתוך הברגה משושה - תבריג פנימי", "Адаптер под ключ, внутренняя резьба", "adapter_thread", S, "alt size d l z D L1 @R SW", tk="female")
T(28, 12, "מתאם לריתוך הברגה משושה - תבריג חיצוני", "Адаптер под ключ, наружная резьба", "adapter_thread", S, "alt size d L z D @R SW", tk="male")
T(29, 6, "מחבר מתוברג מפלסטיק פוליפרופילן מפורק", "Разъёмное соединение PP (американка)", "union", S, "alt size d L z L1 z1 D")
T(29, 12, "רוכב לריתוך / הברגה פולירול תבריג פנימי (משושה)", "Седло с внутренней резьбой", "saddle_thread", S, "alt size d d1 L z D @R SW", "two", tk="female")
T(30, 3, "ברז סמוי (ציפוי כרום)", "Вентиль скрытый, хром", "valve_other", S, "alt size d l z D h h1 h2")
T(30, 3, "ברז סמוי (ציפוי כרום - ללא ידית)", "Вентиль скрытый, хром, без ручки", "valve_other", S, "alt size d l z D h h1")
T(30, 3, "ברז כדורי בין אוגנים", "Кран шаровой межфланцевый", "valve_ball", "flange", "alt size DN d l z D h1 h2")
V = "alt size d l z D h"
T(31, 4, "ברז מעבר ישר", "Вентиль прямой", "valve_other", S, V)
T(31, 4, "ברז אלכסוני עם מניעת זרימה חוזרת", "Вентиль косой с обратным клапаном", "valve_check", S, V)
T(31, 4, "ברז אלכסוני", "Вентиль косой", "valve_other", S, V)
T(32, 7, "ברז כדורי", "Кран шаровой", "valve_ball", S, "alt size d l z D h L1")
T(32, 6, "ברז כדורי פוליפרופילן", "Кран шаровой полипропиленовый", "valve_ball", S, "alt size DN d dk D1 E h H L2 L3", flags=["sku_alt_mismatch"])
T(33, 11, "שרוול ריתוך חשמלי", "Муфта электросварная", "coupling", "EF", "alt size d l h D")
T(33, 1, "פקק לריתוך לתיקון חורים", "Ремонтная пробка для отверстий", "repair", S, "size", "none")
T(33, 7, "צווארון לריתוך לאוגן כולל אטם", "Бурт под фланец, с прокладкой", "flange_adapter", S, "alt size d z z1 D D1 l")
T(34, 7, "אוגן פוליפרופילן / אוגן פלדה מצופה PP", "Фланец PP / сталь в PP", "flange", "flange", "alt size d1 D K d2 b holes", material="other", flags=["material_pp_or_steel_not_specified"])
T(34, 5, "סעפת למונים כניסה תבריג חיצוני", "Коллектор под счётчики, вход НР", "manifold", "thread", "@size outlets L", "none", flags=["thread_is_meter_outlet", "inlet_thread_size_not_printed"])
T(34, 1, "לוחית למיקום נקודת מים", "Планка для водорозеток", "clamp_support", "none", "", "none", material="other", size="254x50")
# --- Heliroma, вода, 35-74
E3 = "kg bag carton"
T(35, 9, "צינור PPR פייזר (מחוזק בסיבי זכוכית) למים חמים וקרים - צינור פולירול הלירומה SDR7.4/PN16", "Труба PPR Faser SDR7.4 PN16", "pipe", "none", "alt size de_min de_max e_min e_max di_min di_max kgm kgm_with_water", sdr=7.4, pn=16, length=4)
T(36, 10, "ברך לריתוך 45° שקע תקע", "Отвод 45° раструбный", "elbow45", S, "alt size A B C D F " + E3, angle=45)
BWE = "alt size A B C D E F G kg model bag carton"
T(37, 7, "ברך לריתוך 45° פנים", "Отвод 45° стыковой", "elbow45", "BW", BWE, angle=45, flags=["dims_identical_to_p39_90deg"])
T(38, 10, "ברך לריתוך 90° שקע תקע", "Отвод 90° раструбный", "elbow90", S, "alt size A B C F " + E3, angle=90)
T(39, 7, "ברך לריתוך 90° פנים", "Отвод 90° стыковой", "elbow90", "BW", BWE, angle=90, flags=["dims_identical_to_p37_45deg"])
T(40, 10, "מסעף לריתוך", "Тройник равный", "tee", S, "alt size A B C D E F " + E3, "tee")
T(41, 6, "מסעף לריתוך פנים", "Тройник стыковой", "tee", "BW", "alt size A B C D E kg model bag carton", "tee")
TR = "alt size A B1 B2 B3 C1 C2 C3 F1 F2 F3 E " + E3
T(42, 11, "מסעף מצרה לריתוך", "Тройник переходной", "tee_reducing", S, TR, "tee3", flags=["dims_header_suspect_B_C"])
T(43, 11, "מסעף מצרה לריתוך (המשך)", "Тройник переходной", "tee_reducing", S, TR, "tee3", flags=["dims_header_suspect_B_C"])
T(44, 10, "מצמד לריתוך", "Муфта", "coupling", S, "alt size A B C F " + E3)
RD = "alt size A B2 C2 D2 F2 B1 C1 D1 F1 " + E3
T(45, 10, "מצמד מצרה לריתוך - פנים/חוץ", "Переход раструб/хвостовик", "reducer", S, RD, "two")
T(46, 12, "מצמד מצרה לריתוך - פנים/חוץ", "Переход раструб/хвостовик", "reducer", S, RD, "two")
T(47, 7, "מצמד מצרה לריתוך - ריתוך פנים", "Переход стыковой", "reducer", "BW", "alt size A B1 B2 C1 C2 D1 D2 " + E3, "two")
T(48, 5, "ברך ריתוך / הברגה לנקודת מים - תבריג פנימי", "Угол с внутренней резьбой", "elbow_thread", S, "alt size A B C E F G @R " + E3, tk="female", angle=90)
T(49, 3, "ברך ריתוך / הברגה לנקודת מים עם משטח ריסון - תבריג פנימי", "Угол-водорозетка с крепёжной планкой, ВР", "elbow_thread", S, "alt size A B C E F G H @R " + E3, tk="female", angle=90)
T(50, 5, "ברך ריתוך / הברגה לנקודת מים - תבריג חיצוני", "Угол с наружной резьбой", "elbow_thread", S, "alt size A B C D E F G @R1 " + E3, tk="male", angle=90)
T(51, 5, "מסעף לריתוך הברגה - תבריג פנימי", "Тройник с внутренней резьбой", "tee_thread", S, "alt size A B C E F G @R " + E3, "teeth", tk="female")
T(52, 5, "מסעף לריתוך הברגה - תבריג חיצוני", "Тройник с наружной резьбой", "tee_thread", S, "alt size A B C D E F G @R1 " + E3, "teeth", tk="male")
T(53, 11, "מתאם לריתוך הברגה עגול - תבריג פנימי", "Адаптер, внутренняя резьба", "adapter_thread", S, "alt size A B1 B2 C D E F G @R kg model bag carton", tk="female")
T(54, 11, "מתאם לריתוך הברגה עגול - תבריג חיצוני", "Адаптер, наружная резьба", "adapter_thread", S, "alt size A B1 B2 C D E F @R1 R2 kg model bag carton", tk="male")
T(55, 9, "מתאם ריתוך/הברגה עם רקורד", "Адаптер с накидной гайкой (ракорд), ВР", "union", S, "alt size A B1 B2 C D1 D2 E F G R1 @R2 kg model bag carton", tk="female")
T(56, 5, "מתאם ריתוך/רקורד משושה תבריג פנימי", "Разъёмный адаптер (ракорд), внутренняя резьба", "union", S, "alt size A B C D1 D2 E F G @R " + E3, tk="female")
T(57, 5, "מתאם ריתוך/רקורד משושה תבריג חיצוני", "Разъёмный адаптер (ракорд), наружная резьба", "union", S, "alt size A B C D1 D2 E F G @R " + E3, tk="male")
T(58, 6, "רוכב לריתוך", "Седло вварное", "saddle", S, "alt size A B C1 C2 C3 D F1 F2 G kg model bag carton", "two")
T(59, 4, "רוכב ריתוך / הברגה תבריג פנים", "Седло с внутренней резьбой", "saddle_thread", S, "alt size A B C1 C2 C3 D F1 F2 @R " + E3, tk="female")
T(60, 4, "רוכב ריתוך/הברגה תבריג חוץ", "Седло с наружной резьбой", "saddle_thread", S, "alt size A B C1 C2 C3 D E F1 F2 @R1 R2 " + E3, tk="male")
T(61, 3, "ברז פרפר", "Вентиль с маховиком (в каталоге «ברז פרפר»)", "valve_other", S, "alt size A B C D1 D2 E F G I R " + E3)
T(62, 3, "ברז סמוי (ציפוי כרום - כולל ידית)", "Вентиль скрытый, хром, с ручкой", "valve_other", S, "alt size A B C D1 D2 D3 E1 E2 F G H1 H2 H3 R I " + E3)
T(63, 3, "ברז סמוי (ציפוי כרום - ללא ידית)", "Вентиль скрытый, хром, без ручки", "valve_other", S, "alt size A B C D1 D2 E E1 F G H1 H2 I R " + E3)
T(64, 10, "ברז כדורי", "Кран шаровой", "valve_ball", S, "alt size A B C D1 D2 E F " + E3)
T(65, 5, "ברז כדורי עם רקורד", "Кран шаровой с ракордами", "valve_ball", S, "alt size A1 A2 A3 B1 B2 B3 C1 C2 F " + E3)
T(66, 7, "צווארון לאוגן - ריתוך שקע תקע", "Бурт под фланец, раструбный", "flange_adapter", S, "alt size A B C C_tol D E F G H I J P " + E3)
FC = "alt size A B C D E F H I K model kg bag carton"
T(67, 6, "צווארון לאוגן - ריתוך פנים", "Бурт под фланец, стыковой", "flange_adapter", "BW", FC)
T(68, 6, "צווארון לאוגן - ריתוך פנים עבור ברז פרפר", "Бурт под фланец для дискового затвора, стыковой", "flange_adapter", "BW", FC)
T(69, 8, "אוגן פלדה מצופה PP", "Фланец стальной в PP", "flange", "flange", "alt size A B C E F R S holes kg model", material="metal")
T(70, 10, "פקק סופי", "Заглушка", "cap", S, "alt size A B1 C F " + E3)
T(71, 4, "פקק סופי - ריתוך פנים", "Заглушка стыковая", "cap", "BW", "alt size A B C F G " + E3)
T(72, 5, "ברך לריתוך חשמלי 45°", "Отвод 45° электросварной", "elbow45", "EF", "alt size carton", angle=45)
T(72, 6, "ברך לריתוך חשמלי 90°", "Отвод 90° электросварной", "elbow90", "EF", "alt size carton", angle=90)
T(73, 6, "מסעף לריתוך חשמלי", "Тройник электросварной", "tee", "EF", "alt size carton", "tee")
T(73, 13, "מצמד לריתוך חשמלי", "Муфта электросварная", "coupling", "EF", "alt size carton")
T(74, 10, "מצמד מצרה לריתוך חשמלי", "Переход электросварной", "reducer", "EF", "alt size carton", "two")
T(74, 3, "קטע מעבר (אומגה)", "Обвод (омега)", "other", S, "alt size A B C D E R " + E3)
# --- Aquatherm, кондиционирование, 80-85
T(80, 16, "צינורות למיזוג אוויר AQUATHERM - blue pipe", "Труба blue pipe (кондиционирование)", "pipe", "none", "len size sdr d S d1 kgm l_per_m")
T(81, 6, "ברך לריתוך 90° ריתוך פנים", "Отвод 90° стыковой", "elbow90", "BW", "alt size sdr d z", angle=90)
T(81, 6, "ברך לריתוך 45° ריתוך פנים", "Отвод 45° стыковой", "elbow45", "BW", "alt size sdr d z", angle=45)
T(82, 6, "מסעף לריתוך", "Тройник равный стыковой", "tee", "BW", "alt size sdr d z", "tee")
T(82, 16, "מסעף מצרה - ריתוך פנים S.W.", "Тройник переходной (S.W.)", "tee_reducing", "BW", "alt size sdr d d1 l l1 z D1", "tee3",
  alts={7: "alt size sdr d d1 l z", 6: "alt size d d1 l z"})
T(83, 6, "פקק סופי - ריתוך פנים", "Заглушка стыковая", "cap", "BW", "alt size sdr D I z d")
T(83, 12, "מצמד מצרה לריתוך - ריתוך פנים, S.W", "Переход (S.W.)", "reducer", "BW", "alt size sdr d d1 I z D", "two",
  alts={6: "alt size sdr d d1 z"})
T(84, 24, "רוכב לריתוך", "Седло вварное", "saddle", S, "alt size D1 d d2 l z2 D", "two")
T(84, 6, "רוכב לריתוך תבריג פנימי", "Седло с внутренней резьбой", "saddle_thread", S, "alt size d d1 l z D @R", "two", tk="female")
T(85, 3, "שרוול ריתוך חשמלי", "Муфта электросварная", "coupling", "EF", "alt size d l h D")
T(85, 6, "צווארון לריתוך לאוגן כולל אטם", "Бурт под фланец, с прокладкой, стыковой", "flange_adapter", "BW", "alt size sdr d I z D d1 l1 z1")
T(85, 3, "אוגן פלדה מצופה PP", "Фланец стальной в PP", "flange", "flange", "alt size d D d1 d2 L holes", material="metal")
# --- Heliroma, кондиционирование, 86-87
HP = "alt size de_min de_max e_min e_max di_min di_max kgm kgm_with_water"
T(86, 13, "צינור PPRCT פייזר (מחוזק בסיבי זכוכית) - SDR11 ו- SDR 7.4", "Труба PPRCT Faser (кондиционирование)", "pipe", "none", HP, sdr="p86", length="bydia")
T(87, 7, "צינור PPRCT פייזר (מחוזק בסיבי זכוכית) - SDR17", "Труба PPRCT Faser SDR17 (кондиционирование)", "pipe", "none", HP, sdr=17, length="bydia")
# --- инструмент, 90-92
TL = dict(brand=HU, material="other")
T(90, 1, 'מזוודת ריתוך קטנה 20-63 מ"מ', "Сварочный набор (чемодан) 20–63", "tool", "none", "", "none", size="20-63", **TL)
T(90, 1, 'פלטת ריתוך גדולה 75-125 מ"מ', "Сварочная плита большая 75–125", "tool", "none", "", "none", size="75-125", **TL)
T(90, 1, 'מכונת פיגורות קלה לקטרים 63-125 מ"מ', "Сварочный станок лёгкий 63–125", "tool", "none", "", "none", size="63-125", **TL)
T(90, 1, 'מכונת פיגורות שולחני 50-125 מ"מ', "Сварочный станок настольный 50–125", "tool", "none", "", "none", size="50-125", **TL)
T(91, 1, 'מברגה לקטרים 63-125 מ"מ (לעבודה בגובה)', "Стяжка с шуруповёртом 63–125 (для работы на высоте)", "tool", "none", "", "none", size="63-125", **TL)
T(91, 10, "תותב ריתוך לצינורות", "Насадка сварочная для труб", "tool", "none", "size", **TL)
T(91, 6, "מקדח עבור רוכבים", "Сверло под сёдла", "tool", "none", "size", **TL)
T(92, 12, "תותב לריתוך רוכב", "Насадка сварочная для сёдел", "tool", "none", "alt size carton", "two", **TL)
T(92, 2, "תותב ריתוך לתיקון חורים", "Насадка для ремонта отверстий", "tool", "none", "size", "none", **TL)
T(92, 1, "פקק ריתוך לתיקון חורים", "Ремонтная пробка для отверстий", "repair", S, "alt size A B C " + E3, "none", brand=HU)

FRAC = {"½": "1/2", "¼": "1/4", "¾": "3/4"}
def thread(s):
    s = re.sub(r"[\"”“’'']+$", "", s.strip())
    s = re.sub(r"^(\d)\s*([½¼¾])$", lambda m: f"{m[1]}.{FRAC[m[2]]}", s)
    s = FRAC.get(s, s)
    s = re.sub(r"^(\d) (\d/\d)$", r"\1.\2", s)
    s = {"1.5": "1.1/2"}.get(s, s)
    if not re.fullmatch(r"\d|\d/\d|\d\.\d/\d", s):
        raise SystemExit(f"непонятная резьба {s!r}")
    return s + '"'

def num(s):
    if re.fullmatch(r"\+?\d+(\.\d+)?", s):
        f = float(s)
        return int(f) if f == int(f) else f
    return s

def merge(ws):
    """слова слева направо -> ячейки справа налево"""
    ws = [w for w in ws if not HEB.search(w[4]) and w[4] not in ("’", ">")]
    cells, note = [], []
    for w in ws:
        t = w[4]
        if t == "(1)":
            note.append("not_for_electrofusion")
            continue
        if cells:
            x1, p = cells[-1]
            near = w[0] - x1 < 7
            frac = re.fullmatch(r"\d/\d[\"”]+", t) and re.search(r"(^|x)[12]$", p)
            spaced = t in ("X", "+", "SDR") or p.endswith((" X", " +", " SDR"))
            if near and (frac or spaced):
                cells[-1] = (w[2], p + " " + t)
                continue
        cells.append((w[2], t))
    return [t for _, t in reversed(cells)], note

def dsplit(size):
    """диаметры из размера; резьба отбрасывается, '63-75-90' -> список"""
    s = re.sub(r"SDR.*", "", size)
    s = re.sub(r"[xX]\s*(\d+\s*)?([½¼¾]|\d/\d)?[\"”“]", "", s)
    out = []
    for part in re.split(r"[xX/]", s):
        ns = [int(n) for n in re.findall(r"\d+", part)]
        out.append(ns[0] if len(ns) == 1 else ns)
    return out

def section(p):
    if p <= 34: return "אספקת מים - AQUATHERM"
    if p <= 74: return "אספקת מים - הלירומה"
    if p <= 85: return "מיזוג אוויר - AQUATHERM"
    if p <= 87: return "מיזוג אוויר - HELIROMA"
    return "כלים ואביזרים"

KNOWN = {20, 25, 32, 40, 50, 63, 75, 90, 110, 125, 160, 200, 250, 315, 355, 400}
# (страница, sku, размер) -> flags; замечания после сверки с изображением
MANUAL = {
    (45, "6002350500", "50x40"): ["sku_looks_odd"],
    (46, "6002580970", "90x75"): ["sku_looks_odd"],
    (81, "925212138", "250"): ["sku_looks_odd"],
    (81, "921912531", "160"): ["sku_looks_odd", "dim_z_looks_odd"],
    (85, "98415738", "250"): ["sku_looks_odd"],
    (83, "992511180", "200X160"): ["sku_alt_mismatch", "sku_looks_odd"],
    (32, "99041396", "50"): ["d_column_conflicts_marking"],
    (32, "99041398", "63"): ["d_column_conflicts_marking"],
    (74, "6005380117", "110x75"): ["sku_alt_maybe_swapped"],
    (74, "6005380110", "110x90"): ["sku_alt_maybe_swapped"],
    (44, "6002000200", "20"): ["weight_looks_odd"],
    (50, "6602090250", "25x3/4”"): ["weight_looks_odd"],
    (55, "6702340400", "40x1 1/2”"): ["weight_looks_odd"],
    (56, "6602000500", "50x1 1/2”"): ["weight_looks_odd"],
    (82, "992513640", "250X200X250"): ["sdr_missing_in_source"],
    (82, "992213619", "200X160X200"): ["dim_z_looks_odd"],
    (82, "992213635", "250X160X250"): ["dim_z_looks_odd"],
    (40, "6002300320", "32"): ["dim_E_looks_odd"],
    (52, "6602330330", "32x3/4”"): ["dims_F_G_look_odd"],
    (28, "9091021325", '90x3"'): ["octagonal_per_footnote"],
    (28, "9091021327", '110x4"'): ["octagonal_per_footnote"],
    (91, "99550946", "50"): ["fixed_drill_machine_only"],
    (91, "99550948", "63"): ["fixed_drill_machine_only"],
    (91, "99550952", "90"): ["fixed_drill_machine_only"],
}

def extract(doc):
    recs, errors, used = [], [], set()
    for page in sorted({s["page"] for s in SPEC}):
        p = doc[page - 1]
        words = sorted(p.get_text("words"))
        aq = page <= 34 or 80 <= page <= 85
        xmin = 172 if aq else 0                      # левее у Aquatherm - подписи чертежа
        anchors = sorted(((w[1] + w[3]) / 2, SKU.match(w[4])[1], w) for w in words if SKU.match(w[4]))
        specs = [s for s in SPEC if s["page"] == page]
        want = sum(s["n"] for s in specs)
        if want != len(anchors):
            errors.append(f"p{page}: ожидалось {want}, найдено {len(anchors)}")
            continue
        i, prev_y = 0, 0
        for s in specs:
            rows = anchors[i:i + s["n"]]
            i += s["n"]
            between = {h for w in words if prev_y <= w[3] and w[1] < rows[0][0] for h in re.findall(r"[\u0590-\u05ff]+", w[4])}
            miss = [h for h in re.findall(r"[\u0590-\u05ff]+", s["he"]) if h not in between]
            if miss: errors.append(f"p{page} заголовок «{s['he']}»: нет слов {miss}")
            prev_y = rows[-1][0]
            for y, sku, aw in rows:
                line = [w for w in words if abs((w[1] + w[3]) / 2 - y) < 4 and (w[0] + w[2]) / 2 > xmin and w is not aw and not (page == 91 and w[4] == "*")]
                cells, flags = merge(line)
                if not s["cols"]: cells = []         # одиночный артикул без таблицы
                cols = s["cols"].split()
                if len(cells) != len(cols):
                    cols = s.get("alts", {}).get(len(cells), "").split()
                    if not cells or len(cells) != len(cols):
                        errors.append(f"p{page} {sku}: {len(cells)} ячеек {cells} против {s['cols']}")
                        continue
                r = dict(sku=sku, sku_alt=None, brand=s.get("brand") or (AQ if aq else HE),
                         material=s.get("material", "PPR"), system=s["system"], type=s["type"], family=None,
                         name_he=s["he"], name_ru=s["ru"], size_raw=s.get("size", ""), d1=None, d2=None, d3=None,
                         thread=None, thread_kind=s.get("tk"), angle=s.get("angle"), sdr=None, pn=s.get("pn"),
                         length_m=None, dims={}, pack_bag=None, pack_carton=None, weight_kg=None,
                         price_ils=None, price_year=None, price_vat=None, section=section(page),
                         file=PDF.name, page=page, flags=flags + s.get("flags", []))
                for c, v in zip(cols, cells):
                    if c == "alt": r["sku_alt"] = v.strip("*")
                    elif c == "size": r["size_raw"] = v
                    elif c == "@size": r["size_raw"], r["thread"] = v, thread(v)
                    elif c[0] == "@": r["thread"] = thread(v)
                    elif c == "sdr": r["sdr"] = num(v)
                    elif c == "len": r["length_m"] = num(v)
                    elif c == "kg":
                        if v == "*": r["flags"].append("value_depends_on_pipe")
                        elif v != "-": r["weight_kg"] = num(v)
                    elif c == "bag": r["pack_bag"] = num(v)
                    elif c == "carton": r["pack_carton"] = num(v)
                    elif c == "kgm": r["dims"]["kg_per_m"] = num(v)
                    elif v == "-": pass
                    elif v == "*": r["dims"][c] = None
                    elif page == 55 and c == "R1": r["dims"][c] = thread(v)
                    else: r["dims"][c] = num(v)
                for k in ("weight_kg", "pack_bag", "pack_carton", "sdr", "length_m"):
                    if r[k] is not None and not isinstance(r[k], (int, float)): errors.append(f"p{page} {sku}: {k}={r[k]!r}")
                if s["d"] != "none":
                    ds = dsplit(r["size_raw"])
                    def put(key, val):
                        if isinstance(val, list):
                            r["dims"][key + "_fits"] = val
                            r["flags"].append("multi_" + key)
                        else: r[key] = val
                    put("d1", ds[0])
                    if s["d"] == "tee": r["d2"] = r["d3"] = r["d1"]
                    elif s["d"] == "two": put("d2", ds[1:] if len(ds) > 2 else ds[1])   # 63x25/20 -> два отвода
                    elif s["d"] == "tee3": r["d2"], r["d3"] = ds[1], ds[2]
                    elif s["d"] == "teeth": r["d3"] = r["d1"]
                if r["type"] == "pipe":
                    if s.get("sdr") == "p86": r["sdr"] = 7.4 if "SDR 7.4" in r["size_raw"] else 11
                    elif s.get("sdr"): r["sdr"] = s["sdr"]
                    L = s.get("length")
                    if L == "bydia": r["length_m"] = 4 if r["d1"] <= 125 else 5.8
                    elif L: r["length_m"] = L
                if 48 <= page <= 57:                 # код завода и sku должны оканчиваться одинаково
                    m = re.findall(r"\d+", r["sku_alt"])[0][-3:]
                    if m not in (sku[6:9], sku[7:10]): r["flags"].append("sku_alt_mismatch")
                r["flags"] += MANUAL.get((page, sku, r["size_raw"]), [])
                used.add((page, sku, r["size_raw"]))
                for k in ("d1", "d2", "d3"):
                    if r[k] is not None and r[k] not in KNOWN: errors.append(f"p{page} {sku}: {k}={r[k]}")
                # самопроверка столбцов: печатный d обязан совпасть с размером (кроме известных опечаток)
                d = r["dims"].get("d")
                if aq and r["type"] not in ("saddle", "saddle_thread", "flange", "cap") and d is not None and r["d1"] is not None \
                        and d != r["d1"] and "valve_ball" != r["type"]:
                    errors.append(f"p{page} {sku}: d={d} против размера {r['size_raw']}")
                recs.append(r)
    for k in MANUAL:
        if k not in used: errors.append(f"MANUAL не применился: {k}")
    # один מק"ט, модели A/B на одной странице (37, 39) -> одна запись, размеры второй модели внутри dims
    out = []
    for r in recs:
        if r["page"] in (37, 39):
            o = next((q for q in out if (q["sku"], q["page"]) == (r["sku"], r["page"])), None)
            if o:
                o["dims"]["model_B"] = {k: v for k, v in r["dims"].items() if k != "model"}
                o["flags"].append("same_sku_two_models_A_B")
                continue
        out.append(r)
    seen = {}
    for r in out: seen.setdefault(r["sku"], []).append(r)
    for rs in seen.values():
        if len(rs) > 1:
            for r in rs:
                others = sorted({q["page"] for q in rs} - {r["page"]})
                r["flags"].append(f"sku_also_on_page_{others[0]}" if others else "duplicate_sku_in_source")
    return out, errors

# ---------------------------------------------------------------- инженерные таблицы
def numrows(page_obj, ymin, ymax, n):
    rows = {}
    for w in page_obj.get_text("words"):
        t, y = w[4], (w[1] + w[3]) / 2
        if ymin < y < ymax and re.fullmatch(r"\d+(,\d+)?", t):
            k = next((q for q in rows if abs(q - y) < 4), y)
            rows.setdefault(k, []).append((w[0], t))
    return [[t for _, t in sorted(v)] for _, v in sorted(rows.items()) if len(v) == n]

def tables(doc):
    k = 72 / 100                                     # координаты сняты с рендера 100 dpi
    def spacing(pg, y0, y1, n):
        pobj = doc[pg - 1]
        head = numrows(pobj, y0 * k, y1 * k, n)[0]
        res = {r[-1]: {d: int(v) for d, v in zip(reversed(head), reversed(r[:-1]))} for r in numrows(pobj, y0 * k, y1 * k, n + 1)}
        assert list(res) == ["0", "20", "30", "40", "50", "60", "70"] and all(len(v) == n for v in res.values()), (pg, res)
        return res
    s12 = spacing(12, 530, 720, 15)
    a, s17 = spacing(79, 640, 850, 17), spacing(79, 886, 1095, 11)
    sdr74 = {dt: {d: v for d, v in r.items() if int(d) <= 32} for dt, r in a.items()}
    sdr11 = {dt: {d: v for d, v in r.items() if int(d) > 32} for dt, r in a.items()}
    def expansion(pg):
        r = numrows(doc[pg - 1], 160 * k, 510 * k, 9)     # 8 значений + длина
        assert len(r) == 10, (pg, r)
        return {x[-1]: {str(dt): int(v) for dt, v in zip(range(10, 90, 10), reversed(x[:-1]))} for x in r}
    e12 = expansion(12)
    assert e12 == expansion(79)
    def pressure(pg, groups, names, wide):
        rows = {}
        for w in doc[pg - 1].get_text("words"):
            y = (w[1] + w[3]) / 2
            if y > 170 and re.fullmatch(r"\d+(,\d)?", w[4]):   # ниже шапки («SDR 17,6»)
                q = next((z for z in rows if abs(z - y) < 4), y)
                rows.setdefault(q, []).append((w[0], w[4]))
        data = []
        for _, r in sorted(rows.items()):
            r = [t for _, t in sorted(r)]
            vals = [t for t in r if "," in t]
            if vals: data.append(([t for t in r if "," not in t], vals))
        seq = [(t, y) for t, ys in groups for y in ys]
        assert len(seq) == len(data), (pg, len(seq), len(data))
        res = {n: {} for n in names}
        for (t, y), (yrs, vals) in zip(seq, data):
            assert str(y) in yrs and len(vals) in wide, (pg, t, y, yrs, vals)
            for n, v in zip(names[-len(vals):], vals): res[n].setdefault(str(t), {})[str(y)] = float(v.replace(",", "."))
        return res
    Y, Q = [1, 5, 10, 25, 50], [10, 25, 50, 100]
    p16 = pressure(16, [(t, Y) for t in (20, 30, 40, 50, 60, 65)] + [(70, [1, 5, 10, 25, 30, 50])],
                   ["green SDR11 S", "green SDR7.4 S", "green SDR6 S", "green SDR7.4 MF", "green SDR9 MF RP"], (4, 5))
    p78 = pressure(78, [(t, Q) for t in (10, 15, 20, 30, 40, 50)] + [(t, [10, 25, 50]) for t in (60, 70, 75)] + [(80, [5, 10, 25]), (90, [5, 10])],
                   ["blue SDR17.6 MF RP", "blue SDR11 MF RP", "blue SDR11 S", "green SDR7.4 MF", "green SDR9 MF RP"], (5,))
    weld = {r[2]: {"heat_s": int(r[1]), "cool_min": int(r[0])} for r in numrows(doc[8], 860 * k, 1050 * k, 3)}
    depth = {"20": 14.5, "25": 16, "32": 18, "40": 20.5, "50": 23.5, "63": 27.5, "75": 30, "90": 33, "110": 37, "125": 40}
    words9 = {w[4] for w in doc[8].get_text("words")}
    assert list(weld) == list(depth) and all(f"{v:.1f}" in words9 for v in depth.values()), weld
    for d in weld: weld[d]["insert_depth_mm"] = depth[d]
    return {
        "source": PDF.name,
        "support_spacing_cm": {
            "note": "Шаг опор в сантиметрах. Ключи: ΔT (K) -> Ø трубы (мм) -> см. Стр. 12 и 79 дают РАЗНЫЕ значения, не смешивать.",
            "water": {"page": 12, "title_he": "מרחקי תליה", "section": "אספקת מים", "sdr": None,
                      "applies_to": "Водоснабжение. SDR и марка в самой таблице НЕ напечатаны; страница озаглавлена «צנרת פייזר», поэтому вывод (не текст каталога): зелёная труба Faser SDR7.4.",
                      "does_not_cover": "Неармированная Aquatherm SDR6 PN20 (стр. 18): отдельного шага опор в каталоге нет.",
                      "flags": ["applies_to_is_inferred"], "by_dT": s12},
            "hvac_SDR7.4": {"page": 79, "section": "מיזוג אוויר", "sdr": 7.4, "applies_to": "Кондиционирование, SDR7.4, Ø20–32", "by_dT": sdr74},
            "hvac_SDR11": {"page": 79, "section": "מיזוג אוויר", "sdr": 11, "applies_to": "Кондиционирование, SDR11, Ø40–450", "by_dT": sdr11},
            "hvac_SDR17.6": {"page": 79, "section": "מיזוג אוויר", "sdr": 17.6, "applies_to": "Кондиционирование, SDR17.6, Ø125–630. Труба Heliroma со стр. 87 — SDR17, в таблице её нет.", "by_dT": s17}},
        "thermal_expansion": {
            "faser": {"pages": [12, 79], "coefficient_mm_per_mK": 0.035, "applies_to": "только труба Faser", "note": "таблицы на стр. 12 и 79 одинаковы",
                      "dL_mm_by_length_m_by_dT": e12},
            "solid_ppr": {"page": 8, "printed": "1.5X100^-3 (1/°C)", "coefficient_mm_per_mK": None, "flags": ["misprint_in_source"],
                          "note": "Напечатано с опечаткой, вероятно 1.5×10^-4 (0.15 мм/м·K). Уточнить в Huliot, прежде чем считать трубу SDR6."}},
        "pressure_temperature_life_bar": {
            "note": "Ключи: тип трубы -> °C -> срок службы, лет -> допустимое давление, бар. S однослойная, MF Faser, RP повышенная стойкость.",
            "water_p16": {"page": 16, "table": p16, "butt_weld_fittings_factor": 0.75, "note": "SDR11 S напечатан только для 20 и 30 °C; у 70 °C есть ещё строка 30 лет."},
            "closed_hvac_p78": {"page": 78, "table": p78},
            "flags": ["Оглавление каталога устарело и ссылается на стр. 59; на самом деле таблицы давления — стр. 16 и 78."]},
        "socket_welding": {"page": 9, "temperature_C": 260, "by_diameter": weld, "method_pages": {"ручная": 9, "75-125 станок": 10}},
        "butt_welding": {"page": 11, "temperature_C": 210, "from_diameter": 160, "times": None, "note": "Времени в каталоге нет: «обратитесь в Huliot»."},
        "pressure_test": {"pages": [13, 94], "initial": {"bar": 15, "bar_SDR17.6": 10, "cycles": 3, "minutes": 5},
                          "main": {"bar": 10, "minutes": 15, "max_drop_bar": 0.5}, "final": {"minutes": 60, "max_drop_bar": 0.5},
                          "flags": ["На графиках стр. 13 стоит 18 бар (начальная) и 15 бар (главная) — противоречит тексту стр. 13 и бланку стр. 94."]},
        "limits": {"uv": {"page": 15, "note": "труба не защищена от УФ"}, "thermal_disinfection": {"page": 17, "C": 70, "minutes": 30},
                   "chlorine_dioxide": {"page": 17, "note": "запрещён"}},
        "by_request_only_no_sku": [{"page": 18, "text": "трубы Ø160–315 и трубы с УФ-защитой"}, {"page": 80, "text": "blue pipe до Ø630"},
                                   {"page": 81, "text": "фитинги до Ø630 (также стр. 82, 84)"}],
    }

def main():
    doc = pymupdf.open(PDF)
    recs, errors = extract(doc)
    folded = {37: 1, 39: 1}                          # строки, сложенные в одну запись (модели A/B)
    total, spec_pages = 0, {s["page"] for s in SPEC}
    for i, p in enumerate(doc, 1):                   # полнота: regex по сырому тексту против записей
        cand = len(re.findall(r"(?<!\d)\d{8,10}(?!\d)", p.get_text()))
        got = sum(r["page"] == i for r in recs) + folded.get(i, 0)
        total += cand
        if cand != got: errors.append(f"стр. {i}: кандидатов {cand}, строк {got}")
        if cand and i not in spec_pages: errors.append(f"стр. {i}: {cand} SKU, но нет описания")
    tb = tables(doc)
    if errors:
        print("\n".join(errors))
        sys.exit(1)
    (DB / "polyroll.jsonl").write_bytes("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs).encode("utf-8"))
    (DB / "polyroll_tables.json").write_bytes((json.dumps(tb, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
    print("кандидатов", total, "записей", len(recs), "с флагами", sum(bool(r["flags"]) for r in recs))
    for key in ("type", "brand", "section"): print(Counter(r[key] for r in recs))
    print(Counter(f for r in recs for f in r["flags"]))

if __name__ == "__main__":
    main()

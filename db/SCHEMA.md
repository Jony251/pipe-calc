# База деталей: формат
Один JSON-объект на строку (JSONL, UTF-8, без BOM). Одна строка = один מק"ט в одном источнике.

| поле | тип | смысл |
|---|---|---|
| sku | str | מק"ט поставщика точно как в файле (Huliot: столбец «מק"ט חוליות», 10 цифр/8 цифр). Обязательно |
| sku_alt | str/null | מק"ט производителя / короткий |
| brand | str | Plasson, Huliot-Aquatherm, Huliot-Heliroma, ... |
| material | str | PPR, PE, PVC, PP, metal, other |
| system | str | чем соединяется: socket (раструбная сварка), EF, BW, mechanical (зажимной), thread, flange, solvent (клей), none (труба, инструмент), other |
| type | str | из списка ниже |
| family | str/null | код серии в каталоге (напр. 0714F6) |
| name_he | str | заголовок таблицы на иврите в ПРАВИЛЬНОМ порядке букв и слов |
| name_ru | str | короткое русское название |
| size_raw | str | размер как напечатан |
| d1,d2,d3 | num/null | Ø труб, мм. Тройник: d1 проход, d2 ветка, d3 второй проход. Переход: d1 большой, d2 малый. רוכב: d1 труба, d2 отвод |
| thread | str/null | резьба в дюймах, напр. 1.1/2" ; если две, через x |
| thread_kind | str/null | male / female |
| angle | num/null | 45, 90 ... |
| sdr, pn | num/null | |
| length_m | num/null | длина палки/бухты |
| dims | obj | прочие размеры с буквами из таблицы, мм (z, l, D, A ...) |
| pack_bag, pack_carton | num/null | |
| weight_kg | num/null | |
| price_ils | num/null | цена как напечатана, без пересчёта |
| price_year | num/null | |
| price_vat | bool/null | true/false только если в файле прямо написано, включён ли מע"מ |
| section | str | раздел каталога |
| file | str | имя PDF |
| page | num | номер страницы PDF (с 1) |
| flags | [str] | сомнения, напр. "sku_looks_odd", "row_unclear", "price_on_request" |

type: pipe, elbow90, elbow45, elbow_other, elbow_thread, tee, tee_reducing, tee_thread, cross, coupling, reducer, adapter_thread, union, saddle, saddle_thread, cap, flange, flange_adapter, gasket, valve_ball, valve_check, valve_other, air_valve, filter, manifold, clamp_support, repair, tool, spare_part, irrigation_controller, meter, other

Неизвестное = null, НЕ угадывать. Сомнительное оставить и поставить flag.

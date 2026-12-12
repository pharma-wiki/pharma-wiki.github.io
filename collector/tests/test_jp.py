from collector.sources import jp
from tools import jp_names


def test_jp_name_pairs_from_monograph_text():
    text = ("第十九改正日本薬局方  アドレナリン 451 .\nアミカシン硫酸塩 \nAmikacin Sulfate \n本品は定量するとき\n"
            "アスコルビン酸・パントテン酸カルシウ\nム錠 \nAscorbic Acid and Calcium Pantothenate Tablets \n"
            "センコツ\nNuphar Rhizome\nNUPHARIS RHIZOMA\n"
            "ピオグリタゾン塩酸塩・メトホルミン塩酸塩錠\nPioglitazone Hydrochloride and Metformin Hydrochloride\nTablets\n本品は\n"
            "塩化タリウム(201Tl)注射液\nThallium (\n201Tl) Chloride Injection\n本品は\n")
    d = jp_names.pairs(text)
    assert d["アミカシン硫酸塩"] == "Amikacin Sulfate"
    assert d["アスコルビン酸・パントテン酸カルシウム錠"] == "Ascorbic Acid and Calcium Pantothenate Tablets"
    assert d["センコツ"] == "Nuphar Rhizome" and "本品は定量するとき" not in d
    assert d["ピオグリタゾン塩酸塩・メトホルミン塩酸塩錠"] == "Pioglitazone Hydrochloride and Metformin Hydrochloride Tablets"
    assert d[jp.key("塩化タリウム(201Tl)注射液")] == "Thallium (201Tl) Chloride Injection"

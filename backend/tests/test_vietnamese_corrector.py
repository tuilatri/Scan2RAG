import pytest

from app.ingestion.vietnamese_corrector import correct


def test_repairs_corrupt_phrases_without_touching_numbers():
    result = correct("ThềElực 2 mắt 18/10; khỏng đạt; bềExếp loại")
    assert "thị lực 2 mắt 18/10" in result
    assert "không đạt" in result
    assert "bị xếp loại" in result


def test_protected_legal_phrase_is_unchanged():
    result = correct("Không gọi nhập ngũ đối với công dân")
    assert "không gọi nhập ngũ" in result.lower()


@pytest.mark.parametrize(
    ("damaged", "expected"),
    [
        ("Thi gian khám sức khỏe", "Thời gian khám sức khỏe"),
        ("Tù ngày 01 tháng 11 đn ht ngày 31 tháng 12", "Từ ngày 01 tháng 11 đến hết ngày 31 tháng 12"),
        ("Khám sức khỏe tuyn sinh quân s", "Khám sức khỏe tuyển sinh quân sự"),
        ("khám súc khe", "khám sức khỏe"),
        ("Đi tưng áp dụng", "Đối tượng áp dụng"),
        ("Viên thi tù + 4D đên dui + 5D", "viễn thị từ + 4D đến dưới + 5D"),
        ("Vin thi tù + 3D đên dui + 4D", "viễn thị từ + 3D đến dưới + 4D"),
        ("Cn thi tù - 3D đên duói - 4D", "cận thị từ - 3D đến dưới - 4D"),
        ("Cân thi tù - 4D đên durói - 5D", "cận thị từ - 4D đến dưới - 5D"),
        ("Cn thi:", "cận thị:"),
        ("Cân thi:", "cận thị:"),
        ("cận thịit", "cần thiết"),
        ("đên", "đến"),
        ("dui", "dưới"),
        ("duói", "dưới"),
        ("durói", "dưới"),
        ("thuc phm vi qun lý", "thuộc phạm vi quản lý"),
        ("thuc pham vi", "thuộc phạm vi"),
        ("trc thuc Bộ Quốc phòng", "trực thuộc Bộ Quốc phòng"),
        ("trc thuc BQP", "trực thuộc BQP"),
        ("trc thuc TW", "trực thuộc TW"),
        ("thuc Trung ưong", "thuộc Trung ương"),
        ("trc thuc S Y t", "trực thuộc Sở Y tế"),
        ("không thuc phm", "không thuộc phạm"),
        ("các đi tung thuc phm vi qun lý", "các đối tượng thuộc phạm vi quản lý"),
        ("các đi tung thuc", "các đối tượng thuộc"),
        ("mc 1.1", "mục 1.1"),
        ("mc 1.2", "mục 1.2"),
        ("mc 2.1", "mục 2.1"),
        ("mc đ trung bình", "mức độ trung bình"),
        ("mc phân loại", "mức phân loại"),
        ("mc cao hon", "mức cao hon"),
        ("mc ti Ph lc IV", "mục tại Ph lc IV"),
        ("mc các bnh", "mắc các bệnh"),
        ("mc bnh cp tính", "mắc bệnh cp tính"),
        ("mc bênh nôi", "mắc bệnh nôi"),
        ("kêt mc", "kết mạc"),
        ("quá mc", "quá mức"),
        ("vuóng mc", "vướng mắc"),
        ("vưóng mc", "vướng mắc"),
        ("mc bnh tt", "mắc bệnh tật"),
        ("mc Bệnh tật", "mắc bệnh tật"),
        ("mc tật khúc xạ", "mắc tật khúc xạ"),
        ("giác mc", "giác mạc"),
        ("vng mc", "võng mạc"),
        ("niêm mc", "niêm mạc"),
        ("phúc mc", "phúc mạc"),
        ("ph mc viêm", "phế mạc viêm"),
        ("tâm mc", "tâm mạc"),
        ("kt mc", "kết mạc"),
        ("bút mc", "bút mực"),
        ("bút bi mc xanh", "bút bi mực xanh"),
        ("mc qun dài", "mặc quần dài"),
        ("đnh mc vt tư", "định mức vt tư"),
        ("mc vói tim", "mức với tim"),
        ("tiu mc 7001", "tiểu mục 7001"),
        ("tit mc 30", "tiết mục 30"),
        ("mc răng sâu", "mục răng sâu"),
        ("danh mc cht ma túy", "danh mục cht ma túy"),
        ("do thuc:", "do thuốc:"),
        ("ng đc thuc", "ng độc thuốc"),
        ("kháng thuc", "kháng thuốc"),
        ("hút thuc", "hút thuốc"),
        ("thuc, vt t tiêu hao", "thuốc, vật tư tiêu hao"),
        ("thuc, vt tu", "thuốc, vật tư"),
        ("thuc tinh", "thuộc tỉnh"),
        ("thuc thành ph", "thuộc thành phố"),
        ("thuc Trung uong", "thuộc Trung ương"),
        ("thuc din min", "thuộc diện min"),
        ("thuc danh mc bnh", "thuộc danh mục bệnh"),
        ("thuc các cơ quan", "thuộc các cơ quan"),
        ("thuc đon v", "thuộc đơn vị"),
        ("thuc Trm y t", "thuộc Trạm y tế"),
        ("thuc tuyn", "thuộc tuyến"),
        ("thuc quyn", "thuộc quyền"),
        ("thuc vào", "thuộc vào"),
        ("thuc đa bàn", "thuộc địa bàn"),
        ("thuc bnh vin", "thuộc bệnh viện"),
        ("thuc thông báo", "thuộc thông báo"),
        ("thuc S Y t", "thuộc Sở Y tế"),
        ("Bênh thuc quán", "Bênh thực quản"),
        ("kích thuc ≥ 5cm", "kích thước ≥ 5cm"),
        ("kích thuóc tù 0,5 cm", "kích thước tù 0,5 cm"),
        ("kích thưc ≥ 5cm", "kích thước ≥ 5cm"),
        ("thuc bàn cân", "thước bàn cân"),
        ("thuc dây đo", "thước dây đo"),
        ("Két thuc ngày", "kết thúc ngày"),
        ("kt thuc ngày", "kết thúc ngày"),
        ("Tú thuc có đ thuc cp cu", "tủ thuốc có đủ thuốc cấp cứu"),
        ("các thuc gây nghin", "các thuốc gây nghiện"),
        ("L thuc thuc gây nghin", "lệ thuộc thuốc gây nghiện"),
        ("k tù ngày", "kể từ ngày"),
        ("thi hành tù ngày", "thi hành từ ngày"),
        ("tù ngày", "Từ ngày"),
        ("tù Quân khu 4", "từ Quân khu 4"),
    ],
)
def test_p9_phrase_rules(damaged: str, expected: str) -> None:
    assert correct(damaged) == expected


@pytest.mark.parametrize(
    "text",
    [
        "tù",
        "thi",
        "cân thiết",
        "kết thúc",
        "thuốc gây nghiện",
        "thực quản",
        "mục đích",
        "vinh th",
        "cận thị",
        "mc 10 - 15",
        "mc 137",
        "mc 1 qun",
        "mc 7000",
        "mc",
    ],
)
def test_p9_false_positive_guards(text: str) -> None:
    assert correct(text) == text


def test_p9_tuy_is_not_corrupted() -> None:
    assert correct("tùy thuc vào") == "tùy thuộc vào"


def test_p9_existing_muc_d_rule_still_works() -> None:
    assert correct("mục đ 1") == "mức độ 1"
